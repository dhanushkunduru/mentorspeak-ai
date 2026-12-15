from sqlalchemy import Column, DateTime, Integer, JSON, String, Text, func, ForeignKey, UniqueConstraint
from sqlalchemy.orm import relationship
from app.database.session import Base

class Assessment(Base):
    __tablename__ = "assessments"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(String, index=True, nullable=False)
    prompt = Column(Text, nullable=False)
    instructions = Column(Text, default="Respond as you would in a real mentoring conversation.")
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    response = Column(Text, default="")
    overall_score = Column(Integer, nullable=True)
    skill_scores = Column(JSON, default=dict)
    feedback = Column(JSON, default=dict)
    questions = relationship("AssessmentQuestion", cascade="all, delete-orphan", passive_deletes=True)
    responses = relationship("AssessmentResponse", cascade="all, delete-orphan", passive_deletes=True)

class AssessmentQuestion(Base):
    __tablename__ = "assessment_questions"
    id = Column(Integer, primary_key=True)
    assessment_id = Column(Integer, ForeignKey("assessments.id", ondelete="CASCADE"), index=True, nullable=False)
    user_id = Column(String, index=True, nullable=False)
    position = Column(Integer, default=0)
    prompt = Column(Text, nullable=False)
    instructions = Column(Text, default="")

class Profile(Base):
    __tablename__ = "profiles"
    user_id = Column(String, primary_key=True)
    name = Column(String(80), nullable=False, default="")
    email = Column(String, nullable=False, index=True)
    focus_areas = Column(JSON, nullable=False, default=list)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

class GuestSession(Base):
    __tablename__ = "guest_sessions"
    token_hash = Column(String(64), primary_key=True)
    user_id = Column(String(36), index=True, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class AssessmentResponse(Base):
    __tablename__ = "assessment_responses"
    id = Column(Integer, primary_key=True)
    assessment_id = Column(Integer, ForeignKey("assessments.id", ondelete="CASCADE"), index=True, nullable=False)
    user_id = Column(String, index=True, nullable=False)
    answer = Column(Text, nullable=False)
    transcript = Column(Text)
    audio_reference = Column(String)
    overall_score = Column(Integer)
    skill_scores = Column(JSON, default=dict)
    evaluation = Column(JSON, default=dict)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    reports = relationship("EvaluationReport", cascade="all, delete-orphan", passive_deletes=True)

class EvaluationReport(Base):
    __tablename__ = "evaluation_reports"
    id = Column(Integer, primary_key=True)
    response_id = Column(Integer, ForeignKey("assessment_responses.id", ondelete="CASCADE"), unique=True, nullable=False)
    user_id = Column(String, index=True, nullable=False)
    report = Column(JSON, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class SkillProgress(Base):
    __tablename__ = "skill_progress"
    __table_args__ = (UniqueConstraint("user_id", "skill", name="uq_skill_progress_user_skill"),)
    id = Column(Integer, primary_key=True)
    user_id = Column(String, index=True, nullable=False)
    skill = Column(String, nullable=False)
    latest_score = Column(Integer, nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

class Lesson(Base):
    __tablename__ = "lessons"
    __table_args__ = (UniqueConstraint("user_id", "topic", name="uq_lessons_user_topic"),)
    id = Column(Integer, primary_key=True)
    user_id = Column(String, index=True, nullable=False)
    topic = Column(String, nullable=False)
    content = Column(JSON, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class LessonProgress(Base):
    __tablename__ = "lesson_progress"
    __table_args__ = (UniqueConstraint("user_id", "topic", name="uq_lesson_progress_user_topic"),)
    id = Column(Integer, primary_key=True)
    user_id = Column(String, index=True, nullable=False)
    topic = Column(String, nullable=False)
    lesson_id = Column(Integer, ForeignKey("lessons.id", ondelete="CASCADE"))
    completed = Column(Integer, default=0)
    content = Column(JSON, default=dict)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

class DailyTask(Base):
    __tablename__ = "daily_tasks"
    id = Column(Integer, primary_key=True)
    user_id = Column(String, index=True, nullable=False)
    title = Column(String, nullable=False)
    completed = Column(Integer, default=0)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class Roleplay(Base):
    __tablename__ = "roleplays"
    id = Column(Integer, primary_key=True)
    user_id = Column(String, index=True, nullable=False)
    scenario = Column(Text, nullable=False)
    messages = Column(JSON, default=list)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    turns = relationship("RoleplayMessage", cascade="all, delete-orphan", passive_deletes=True)

class RoleplayMessage(Base):
    __tablename__ = "roleplay_messages"
    id = Column(Integer, primary_key=True)
    roleplay_id = Column(Integer, ForeignKey("roleplays.id", ondelete="CASCADE"), index=True, nullable=False)
    user_id = Column(String, index=True, nullable=False)
    speaker = Column(String, nullable=False)
    text = Column(Text, nullable=False)
    evaluation = Column(JSON)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class WeeklyReport(Base):
    __tablename__ = "weekly_reports"
    __table_args__ = (UniqueConstraint("user_id", "week_start", name="uq_weekly_report_user_week"),)
    id = Column(Integer, primary_key=True)
    user_id = Column(String, index=True, nullable=False)
    week_start = Column(DateTime(timezone=True), nullable=False, index=True)
    report = Column(JSON, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
