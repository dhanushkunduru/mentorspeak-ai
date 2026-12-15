from pydantic import BaseModel, Field

class ProfileRequest(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    email: str = Field(min_length=3, max_length=320)
    focus_areas: list[str] | None = Field(default=None, max_length=8)

class SubmitAnswer(BaseModel):
    answer: str = Field(min_length=1, max_length=12000)

class TopicRequest(BaseModel):
    topic: str = Field(min_length=2, max_length=120)

class TextRequest(BaseModel):
    text: str = Field(min_length=1, max_length=5000)

class AssessmentRequest(BaseModel):
    focus_areas: list[str] = Field(default_factory=list, max_length=8)

class EvaluateRequest(BaseModel):
    answer: str = Field(min_length=1, max_length=12000)
    assessment_id: int | None = None
    prompt: str | None = Field(default=None, max_length=4000)

class RoleplayTurnRequest(BaseModel):
    session_id: int
    answer: str = Field(min_length=1, max_length=12000)

class AssessmentOutput(BaseModel):
    prompt: str = ""
    instructions: str = "Respond as you would in a real mentoring conversation."
    questions: list["AssessmentQuestionOutput"] = Field(min_length=1,max_length=3)

class AssessmentQuestionOutput(BaseModel):
    prompt: str = Field(min_length=3,max_length=800)
    instructions: str = ""
    category: str = "communication"

class Correction(BaseModel):
    original: str = ""
    corrected: str = ""
    professional: str = ""
    explanation: str = ""

class CorrectionOutput(BaseModel):
    original: str
    corrected: str
    professional: str
    explanation: str

class EvaluationOutput(BaseModel):
    overall_score: int = Field(ge=0, le=100)
    skill_scores: dict[str, int] = Field(default_factory=dict)
    strengths: list[str] = Field(default_factory=list)
    weak_areas: list[str] = Field(default_factory=list)
    corrections: list[Correction] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)
    mistakes_identified: list[str] = Field(default_factory=list)

class LessonOutput(BaseModel):
    title: str
    explanation: str
    example: str = ""
    exercise: str = ""

class TasksOutput(BaseModel):
    tasks: list[str] = Field(min_length=1, max_length=5)

class RoleplayScenarioOutput(BaseModel):
    scenario: str
    opening_line: str

class RoleplayReplyOutput(BaseModel):
    reply: str

class WeeklyReportOutput(BaseModel):
    summary: str
    average_score: int = Field(ge=0, le=100)
    best_skill: str = ""
    weakest_skill: str = ""
    repeated_mistakes: list[str] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)
