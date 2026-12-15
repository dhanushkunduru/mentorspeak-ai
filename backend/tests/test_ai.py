import asyncio

from app.services import ai


def test_evaluation_uses_weighted_rubric_and_actual_answer(monkeypatch):
    seen={}
    async def fake_ask(prompt):
        seen['prompt']=prompt
        return {
            "overall_score":99,
            "skill_scores":{"grammar":18,"vocabulary":12,"clarity":17,"professionalism":19,"fluency":13,"relevance":9},
            "strengths":["Clear explanation"],"weak_areas":[],"corrections":[],"recommendations":[]
        }
    monkeypatch.setattr(ai,'ask_ai',fake_ask)
    result=asyncio.run(ai.evaluate('I explain loops with a small example.','Explain a technical idea.'))
    assert 'I explain loops with a small example.' in seen['prompt']
    assert result['overall_score']==88
    assert result['skill_scores']['grammar']==18
