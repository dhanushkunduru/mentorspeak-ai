import json
import re
import logging
import asyncio
from fastapi import HTTPException
from app.core.config import settings
from app.schemas.api import AssessmentOutput, EvaluationOutput, LessonOutput, TasksOutput, RoleplayScenarioOutput, RoleplayReplyOutput, WeeklyReportOutput, Correction, CorrectionOutput

logger=logging.getLogger(__name__)

async def _generate_content(contents, *, json_output: bool = False, timeout_ms: int = 60000):
    if not settings.gemini_api_key:
        raise HTTPException(status_code=503, detail="AI is not configured yet. Add GEMINI_API_KEY to backend/.env.")
    try:
        from google import genai
        from google.genai import types

        client = genai.Client(
            api_key=settings.gemini_api_key,
            http_options=types.HttpOptions(timeout=timeout_ms),
        )
        config = types.GenerateContentConfig(
            response_mime_type="application/json" if json_output else "text/plain",
            temperature=0.65 if json_output else 0,
        )
        async with client.aio as async_client:
            for attempt in range(3):
                try:
                    response = await async_client.models.generate_content(
                        model=settings.gemini_model,
                        contents=contents,
                        config=config,
                    )
                    break
                except Exception as exc:
                    status=getattr(exc,"code",None) or getattr(exc,"status_code",None)
                    transient=status in {408,429,500,502,503,504} or type(exc).__name__ in {"TimeoutException","ConnectTimeout","ReadTimeout"}
                    if not transient or attempt==2:
                        raise
                    await asyncio.sleep(.5*(2**attempt))
        if not response.text:
            raise ValueError("Gemini returned an empty response")
        return response.text
    except HTTPException:
        raise
    except ModuleNotFoundError as exc:
        raise HTTPException(status_code=503, detail="The Google Gen AI SDK is not installed. Run python -m pip install -r requirements.txt in the backend folder.") from exc
    except Exception as exc:
        safe_error=str(exc).replace(settings.gemini_api_key,"[REDACTED]") if settings.gemini_api_key else str(exc)
        logger.error("Gemini SDK request failed for model %s (%s): %s",settings.gemini_model,type(exc).__name__,safe_error[:600])
        status=getattr(exc,"code",None) or getattr(exc,"status_code",None)
        if status==429 or status in {500,502,503,504}:
            raise HTTPException(status_code=503,detail="The AI service is temporarily busy or unavailable. Please retry shortly.") from exc
        raise HTTPException(status_code=502, detail="The AI service could not complete the request. Check the Gemini key, model, and network, then retry.") from exc

async def ask_ai(prompt: str) -> dict:
    try:
        raw = await _generate_content(prompt, json_output=True)
        return json.loads(re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip()))
    except HTTPException:
        raise
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=502, detail="The AI service could not return a valid response. Please retry.") from exc

async def generate_assessment(history: list[dict]) -> dict:
    raw=await ask_ai("Generate a fresh daily English communication assessment with 2 or 3 short exercises for a mentor. Vary exercise types across speaking, technical explanation, grammar, vocabulary, sentence correction, professional/polite wording, or student/colleague/manager scenarios. Adapt prompt difficulty and target the weakest skills using this mentor's actual recent results and stated focus areas. Do not copy prior prompts. Return JSON with prompt, instructions, and questions array (each item has prompt, instructions, category). History: " + json.dumps(history[-5:]))
    try: return AssessmentOutput.model_validate(raw).model_dump()
    except Exception as exc: raise HTTPException(status_code=502,detail="AI returned an invalid assessment. Please retry.") from exc

async def evaluate(answer: str, prompt: str) -> dict:
    schema = {"overall_score": 0, "skill_scores": {"grammar": 0, "vocabulary": 0, "clarity": 0, "professionalism": 0, "fluency": 0, "relevance": 0}, "strengths": [], "weak_areas": [], "mistakes_identified": [], "corrections": [{"original": "", "corrected": "", "professional": "", "explanation": ""}], "recommendations": []}
    raw = await ask_ai("Evaluate only observable language evidence from the response. Never infer emotions, personality, or hidden intent. Use these exact maximum rubric weights: grammar and sentence formation 20/100; vocabulary 15/100; clarity 20/100; professional and polite communication 20/100; fluency and sentence flow 15/100; relevance and completeness 10/100. Return itemized mistakes_identified, corrected sentences in corrections.corrected, professional alternatives in corrections.professional, strengths, weak_areas, and actionable recommendations. Return JSON matching this schema: " + json.dumps(schema) + " Prompt: " + prompt + " Response: " + answer)
    try: result=EvaluationOutput.model_validate(raw).model_dump()
    except Exception as exc: raise HTTPException(status_code=502,detail="AI returned invalid evaluation data. Please retry.") from exc
    weights={"grammar":20,"vocabulary":15,"clarity":20,"professionalism":20,"fluency":15,"relevance":10}
    if any(key not in result["skill_scores"] for key in weights):
        raise HTTPException(status_code=502,detail="AI evaluation is missing rubric scores. Please retry.")
    result["skill_scores"]={key:max(0,min(limit,int(result["skill_scores"][key]))) for key,limit in weights.items()}
    result["overall_score"] = sum(result["skill_scores"].values())
    if not result.get("mistakes_identified"):
        result["mistakes_identified"]=[item.get("explanation","") for item in result.get("corrections",[]) if item.get("explanation")]
    return result

async def lesson(topic: str) -> dict:
    raw=await ask_ai(f"Create a concise practical English mentoring mini lesson for the topic '{topic}'. Return JSON with title, explanation, example, exercise.")
    try: return LessonOutput.model_validate(raw).model_dump()
    except Exception as exc: raise HTTPException(status_code=502,detail="AI returned an invalid lesson. Please retry.") from exc

async def generate_sentence_correction(text: str) -> dict:
    raw=await ask_ai('Correct the grammar and sentence formation while preserving the original meaning. Return JSON with original, corrected, professional, explanation. Sentence: '+text)
    try: return CorrectionOutput.model_validate(raw).model_dump()
    except Exception as exc: raise HTTPException(502,'AI returned invalid correction data. Please retry.') from exc

async def generate_professional_rewrite(text: str) -> dict:
    raw=await ask_ai('Rewrite this message in clear, polite, professional English while preserving the intended meaning. Do not invent a different intention. Return JSON with original, corrected, professional, explanation. Message: '+text)
    try: return CorrectionOutput.model_validate(raw).model_dump()
    except Exception as exc: raise HTTPException(502,'AI returned invalid rewrite data. Please retry.') from exc

async def generate_daily_tasks(feedback: dict) -> list[str]:
    raw=await ask_ai('Generate three short, specific English communication practice tasks from this mentor evaluation. Return JSON {"tasks":["..."]}. Evaluation: '+json.dumps(feedback))
    try: return TasksOutput.model_validate(raw).tasks
    except Exception as exc: raise HTTPException(502,'AI returned invalid practice tasks. Please retry.') from exc

async def generate_roleplay_scenario() -> dict:
    raw=await ask_ai('Create a realistic communication roleplay for a mentor. Return JSON with a concise scenario and the other person\'s opening_line.')
    try: return RoleplayScenarioOutput.model_validate(raw).model_dump()
    except Exception as exc: raise HTTPException(502,'AI returned an invalid roleplay scenario. Please retry.') from exc

async def generate_roleplay_reply(scenario: str, messages: list[dict]) -> dict:
    raw=await ask_ai('Continue as the other person in this mentor conversation. Reply in character in one or two natural sentences. Return JSON {"reply":"..."}. Scenario: '+scenario+' Conversation: '+json.dumps(messages))
    try: return RoleplayReplyOutput.model_validate(raw).model_dump()
    except Exception as exc: raise HTTPException(502,'AI returned an invalid roleplay turn. Please retry.') from exc

async def generate_weekly_report(history: list[dict]) -> dict:
    raw=await ask_ai('Create a personal weekly communication practice report using only this saved user data. Return JSON with summary, average_score, best_skill, weakest_skill, repeated_mistakes, recommendations. Data: '+json.dumps(history))
    try: return WeeklyReportOutput.model_validate(raw).model_dump()
    except Exception as exc: raise HTTPException(502,'AI returned an invalid weekly report. Please retry.') from exc

async def transcribe_audio(content: bytes, mime_type: str) -> str:
    if not settings.gemini_api_key:
        raise HTTPException(status_code=503, detail="Speech transcription is not configured. Add GEMINI_API_KEY or type your response.")
    try:
        from google.genai import types
        return (await _generate_content([
            "Transcribe the spoken words exactly. Return only the transcript; do not evaluate or summarize.",
            types.Part.from_bytes(data=content, mime_type=mime_type),
        ], timeout_ms=90000)).strip()
    except HTTPException:
        raise
    except ModuleNotFoundError as exc:
        raise HTTPException(status_code=503, detail="The Google Gen AI SDK is not installed. Run python -m pip install -r requirements.txt in the backend folder.") from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail="Speech transcription failed. Please try again or type your response.") from exc
