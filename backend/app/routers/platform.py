from datetime import date, datetime, timedelta, timezone
import re
import secrets
import uuid
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session
from sqlalchemy import desc
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from app.core.auth import current_user, bearer, token_hash
from app.core.config import settings
from app.database.session import get_db
from app.models.records import Assessment, AssessmentQuestion, AssessmentResponse, EvaluationReport, Profile, GuestSession, SkillProgress, WeeklyReport, Lesson, LessonProgress, DailyTask, Roleplay, RoleplayMessage
from app.schemas.api import AssessmentRequest, EvaluateRequest, RoleplayTurnRequest, SubmitAnswer, TopicRequest, TextRequest, ProfileRequest
from app.services.ai import evaluate, generate_assessment, lesson, generate_sentence_correction, generate_professional_rewrite, generate_daily_tasks, generate_roleplay_scenario, generate_roleplay_reply, generate_weekly_report, transcribe_audio

router = APIRouter()

def normalized_profile(name: str, email: str):
    normalized_name=name.strip()
    normalized_email=email.strip().lower()
    if not normalized_name or len(normalized_name)>80:
        raise HTTPException(422,'Enter your full name (up to 80 characters).')
    if not re.fullmatch(r"[^@\s]+@[^@\s.]+(?:\.[^@\s.]+)+",normalized_email):
        raise HTTPException(422,'Enter a valid email address.')
    return normalized_name,normalized_email

def utc_day_bounds():
    start=datetime.combine(datetime.now(timezone.utc).date(),datetime.min.time(),tzinfo=timezone.utc)
    return start,start+timedelta(days=1)

def utc_datetime(value):
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)

@router.get('/auth/me')
async def me(user=Depends(current_user),db:Session=Depends(get_db)):
    profile=db.query(Profile).filter_by(user_id=user['id']).first()
    return {**user,"name":profile.name if profile else "","email":profile.email if profile else user.get('email'),"focus_areas":profile.focus_areas if profile else [],"created_at":profile.created_at if profile else None}

@router.post('/auth/guest')
async def create_guest(body:ProfileRequest,db:Session=Depends(get_db)):
    if settings.supabase_url and settings.supabase_anon_key:
        raise HTTPException(409,'Supabase anonymous sign-in is configured. Use the configured Supabase session.')
    if settings.app_env.lower() == 'production':
        raise HTTPException(503,'Configure Supabase anonymous authentication for production sessions.')
    name,email=normalized_profile(body.name,body.email)
    user_id=str(uuid.uuid4())
    raw_token=secrets.token_urlsafe(48)
    expires_at=datetime.now(timezone.utc)+timedelta(days=30)
    db.add(Profile(user_id=user_id,name=name,email=email))
    db.add(GuestSession(token_hash=token_hash(raw_token),user_id=user_id,expires_at=expires_at))
    db.commit()
    return {"access_token":raw_token,"token_type":"bearer","expires_at":expires_at,"profile":{"id":user_id,"name":name,"email":email}}

@router.post('/api/auth/session')
async def upsert_session(body:ProfileRequest,credentials=Depends(bearer),db:Session=Depends(get_db)):
    name,email=normalized_profile(body.name,body.email)
    if credentials:
        user=await current_user(credentials,db)
        profile=db.query(Profile).filter_by(user_id=user['id']).first()
        if profile:
            profile.name=name;profile.email=email
            if body.focus_areas is not None: profile.focus_areas=body.focus_areas
        else:
            profile=Profile(user_id=user['id'],name=name,email=email,focus_areas=body.focus_areas or [])
            db.add(profile)
        db.commit();db.refresh(profile)
        return {"profile":{"id":user['id'],"name":profile.name,"email":profile.email,"focus_areas":profile.focus_areas or []}}
    if settings.supabase_url and settings.supabase_anon_key or settings.app_env.lower()=='production':
        raise HTTPException(401,'Continue with the existing name and email session to create your MentorSpeak profile.')
    user_id=str(uuid.uuid4());raw_token=secrets.token_urlsafe(48)
    expires_at=datetime.now(timezone.utc)+timedelta(days=30)
    profile=Profile(user_id=user_id,name=name,email=email,focus_areas=body.focus_areas or [])
    db.add(profile);db.add(GuestSession(token_hash=token_hash(raw_token),user_id=user_id,expires_at=expires_at));db.commit()
    return {"access_token":raw_token,"token_type":"bearer","expires_at":expires_at,"profile":{"id":user_id,"name":name,"email":email,"focus_areas":profile.focus_areas}}

@router.post('/auth/logout')
async def logout_guest(credentials=Depends(bearer),user=Depends(current_user),db:Session=Depends(get_db)):
    if not user.get('local') or not credentials:
        raise HTTPException(400,'This session is managed by Supabase. Sign out through the app.')
    db.query(GuestSession).filter_by(token_hash=token_hash(credentials.credentials),user_id=user['id']).delete(synchronize_session=False)
    db.commit()
    return {"signed_out":True}

@router.put('/auth/profile')
async def save_profile(body:ProfileRequest,user=Depends(current_user),db:Session=Depends(get_db)):
    name,email=normalized_profile(body.name,body.email)
    insert_stmt=pg_insert if db.bind.dialect.name=='postgresql' else sqlite_insert
    values={"user_id":user['id'],"name":name,"email":email}
    if body.focus_areas is not None: values['focus_areas']=body.focus_areas
    update_values={"name":name,"email":email,"updated_at":datetime.now(timezone.utc)}
    if body.focus_areas is not None: update_values['focus_areas']=body.focus_areas
    db.execute(insert_stmt(Profile).values(**values).on_conflict_do_update(index_elements=[Profile.user_id],set_=update_values))
    db.commit()
    profile=db.query(Profile).filter_by(user_id=user['id']).first()
    return {"id":user['id'],"name":profile.name,"email":profile.email,"created_at":profile.created_at}

@router.post('/ai/sentence-correction')
async def sentence_correction(body:TextRequest,user=Depends(current_user)):
    return await generate_sentence_correction(body.text)

@router.post('/ai/professional-rewrite')
async def professional_rewrite(body:TextRequest,user=Depends(current_user)):
    return await generate_professional_rewrite(body.text)

@router.get('/assessments/today')
@router.get('/api/assessments/daily')
async def today(user=Depends(current_user), db: Session=Depends(get_db)):
    start,end=utc_day_bounds()
    item = db.query(Assessment).filter(Assessment.user_id==user['id'], Assessment.created_at >= start,Assessment.created_at<end).order_by(desc(Assessment.created_at)).first()
    if not item: return None
    questions=db.query(AssessmentQuestion).filter_by(assessment_id=item.id,user_id=user['id']).order_by(AssessmentQuestion.position).all()
    return {"id":item.id,"prompt":item.prompt,"instructions":item.instructions,"questions":[{"id":q.id,"prompt":q.prompt,"instructions":q.instructions} for q in questions]}

@router.post('/assessments/generate')
@router.post('/api/assessments/daily')
async def create_assessment(body:AssessmentRequest, user=Depends(current_user), db: Session=Depends(get_db)):
    start,end=utc_day_bounds()
    existing = db.query(Assessment).filter(Assessment.user_id==user['id'], Assessment.created_at >= start,Assessment.created_at<end).first()
    if existing:
        questions=db.query(AssessmentQuestion).filter_by(assessment_id=existing.id,user_id=user['id']).order_by(AssessmentQuestion.position).all()
        return {"id":existing.id,"prompt":existing.prompt,"instructions":existing.instructions,"questions":[{"id":q.id,"prompt":q.prompt,"instructions":q.instructions} for q in questions]}
    history = [{"prompt":a.prompt,"score":a.overall_score,"skills":a.skill_scores} for a in db.query(Assessment).filter(Assessment.user_id==user['id'],Assessment.overall_score.isnot(None)).order_by(desc(Assessment.created_at)).limit(5)]
    profile=db.query(Profile).filter_by(user_id=user['id']).first()
    if body.focus_areas:
        if not profile:
            profile=Profile(user_id=user['id'],name='',email=user.get('email') or '',focus_areas=body.focus_areas)
            db.add(profile)
        else: profile.focus_areas=body.focus_areas
        db.commit()
    focus_areas=(body.focus_areas or (profile.focus_areas if profile else []) or [])
    generated = await generate_assessment(history+[{'focus_areas':focus_areas}] if focus_areas else history)
    questions=generated.get('questions') or [{"prompt":generated.get('prompt',''),"instructions":generated.get('instructions','')}]
    combined_prompt='\n'.join(f"{index+1}. {question['prompt']}" for index,question in enumerate(questions))
    item=Assessment(user_id=user['id'],prompt=combined_prompt,instructions=generated.get('instructions','Respond naturally.'))
    if not item.prompt: raise HTTPException(502,'AI did not provide a practice prompt.')
    db.add(item);db.flush()
    for index,question in enumerate(questions):
        db.add(AssessmentQuestion(assessment_id=item.id,user_id=user['id'],position=index,prompt=question['prompt'],instructions=question.get('instructions','')))
    db.commit();db.refresh(item)
    return {"id":item.id,"prompt":item.prompt,"instructions":item.instructions,"questions":questions}

@router.get('/assessments/history')
async def assessment_history(user=Depends(current_user),db:Session=Depends(get_db)):
    items=db.query(Assessment).filter_by(user_id=user['id']).order_by(desc(Assessment.created_at)).limit(100).all()
    return [{"id":i.id,"prompt":i.prompt,"created_at":i.created_at,"overall_score":i.overall_score,"skill_scores":i.skill_scores} for i in items]

@router.get('/assessments/{assessment_id}')
async def get_assessment(assessment_id:int,user=Depends(current_user),db:Session=Depends(get_db)):
    item=db.query(Assessment).filter_by(id=assessment_id,user_id=user['id']).first()
    if not item: raise HTTPException(404,'Assessment not found.')
    questions=db.query(AssessmentQuestion).filter_by(assessment_id=item.id,user_id=user['id']).order_by(AssessmentQuestion.position).all()
    return {"id":item.id,"prompt":item.prompt,"instructions":item.instructions,"questions":[{"prompt":q.prompt,"instructions":q.instructions} for q in questions],"answer":item.response,"overall_score":item.overall_score,"skill_scores":item.skill_scores,"feedback":item.feedback}

@router.delete('/assessments/{assessment_id}')
async def delete_assessment(assessment_id:int,user=Depends(current_user),db:Session=Depends(get_db)):
    item=db.query(Assessment).filter_by(id=assessment_id,user_id=user['id']).first()
    if not item: raise HTTPException(404,'Assessment not found.')
    response_ids=[row.id for row in db.query(AssessmentResponse.id).filter_by(assessment_id=item.id,user_id=user['id']).all()]
    if response_ids:
        db.query(EvaluationReport).filter(EvaluationReport.user_id==user['id'],EvaluationReport.response_id.in_(response_ids)).delete(synchronize_session=False)
        db.query(AssessmentResponse).filter(AssessmentResponse.user_id==user['id'],AssessmentResponse.id.in_(response_ids)).delete(synchronize_session=False)
    db.query(AssessmentQuestion).filter_by(assessment_id=item.id,user_id=user['id']).delete(synchronize_session=False)
    db.delete(item)
    remaining=db.query(AssessmentResponse).filter_by(user_id=user['id']).order_by(desc(AssessmentResponse.created_at)).all()
    latest={}
    for response in remaining:
        for skill,score in (response.skill_scores or {}).items(): latest.setdefault(skill,score)
    for progress in db.query(SkillProgress).filter_by(user_id=user['id']).all():
        if progress.skill not in latest: db.delete(progress)
        else: progress.latest_score=latest[progress.skill]
    db.query(WeeklyReport).filter_by(user_id=user['id']).delete(synchronize_session=False)
    db.commit();return {"deleted":True}

@router.get('/evaluation/{response_id}')
async def get_evaluation(response_id:int,user=Depends(current_user),db:Session=Depends(get_db)):
    row=db.query(EvaluationReport).filter_by(response_id=response_id,user_id=user['id']).first()
    if not row: raise HTTPException(404,'Evaluation not found.')
    return row.report

@router.post('/assessments/{assessment_id}/submit')
async def submit(assessment_id:int, body:SubmitAnswer, user=Depends(current_user), db:Session=Depends(get_db)):
    item=db.query(Assessment).filter_by(id=assessment_id,user_id=user['id']).first()
    if not item: raise HTTPException(404,'Assessment not found.')
    report=await evaluate(body.answer,item.prompt)
    item.response=body.answer;item.overall_score=report['overall_score'];item.skill_scores=report.get('skill_scores',{});item.feedback=report
    response=AssessmentResponse(assessment_id=item.id,user_id=user['id'],answer=body.answer,transcript=body.answer,overall_score=report['overall_score'],skill_scores=report['skill_scores'],evaluation=report)
    db.add(response);db.flush();db.add(EvaluationReport(response_id=response.id,user_id=user['id'],report=report))
    for skill,score in report['skill_scores'].items():
        progress=db.query(SkillProgress).filter_by(user_id=user['id'],skill=skill).first()
        if progress: progress.latest_score=score
        else: db.add(SkillProgress(user_id=user['id'],skill=skill,latest_score=score))
    db.commit()
    return report

@router.post('/api/evaluate')
async def evaluate_response(body:EvaluateRequest,user=Depends(current_user),db:Session=Depends(get_db)):
    if body.assessment_id is not None:
        item=db.query(Assessment).filter_by(id=body.assessment_id,user_id=user['id']).first()
        if not item: raise HTTPException(404,'Assessment not found.')
    else:
        item=Assessment(user_id=user['id'],prompt=body.prompt or 'General professional communication practice.')
        db.add(item);db.flush()
    report=await evaluate(body.answer,item.prompt)
    item.response=body.answer;item.overall_score=report['overall_score'];item.skill_scores=report.get('skill_scores',{});item.feedback=report
    response=AssessmentResponse(assessment_id=item.id,user_id=user['id'],answer=body.answer,transcript=body.answer,overall_score=report['overall_score'],skill_scores=report['skill_scores'],evaluation=report)
    db.add(response);db.flush();db.add(EvaluationReport(response_id=response.id,user_id=user['id'],report=report))
    for skill,score in report['skill_scores'].items():
        progress=db.query(SkillProgress).filter_by(user_id=user['id'],skill=skill).first()
        if progress: progress.latest_score=score
        else: db.add(SkillProgress(user_id=user['id'],skill=skill,latest_score=score))
    db.commit()
    return {**report,'response_id':response.id,'assessment_id':item.id}

@router.post('/speech/transcribe')
@router.post('/api/voice/transcribe')
async def transcribe(file:UploadFile=File(...), user=Depends(current_user)):
    allowed={'audio/webm','audio/ogg','audio/wav','audio/x-wav','audio/mpeg','audio/mp4','audio/aac','audio/flac','audio/mp3'}
    mime_type=(file.content_type or '').split(';')[0].lower()
    if mime_type not in allowed: raise HTTPException(415,'This audio format is not supported. Try a WebM, OGG, WAV, MP3, MP4, AAC, or FLAC recording.')
    audio=await file.read(10*1024*1024+1)
    if len(audio)>10*1024*1024: raise HTTPException(413,'Audio must be smaller than 10 MB.')
    if not audio: raise HTTPException(400,'The recording is empty. Record again or type your answer.')
    transcript=await transcribe_audio(audio,mime_type)
    return {"transcript":transcript}

@router.post('/lessons/generate')
async def generate_lesson(body:TopicRequest, user=Depends(current_user), db:Session=Depends(get_db)):
    lesson_row=db.query(Lesson).filter_by(user_id=user['id'],topic=body.topic).first()
    row=db.query(LessonProgress).filter_by(user_id=user['id'],topic=body.topic).first()
    if lesson_row:
        if not row:
            row=LessonProgress(user_id=user['id'],topic=body.topic,lesson_id=lesson_row.id);db.add(row);db.commit()
        return lesson_row.content
    lesson_data=await lesson(body.topic)
    lesson_row=Lesson(user_id=user['id'],topic=body.topic,content=lesson_data);db.add(lesson_row);db.flush()
    if row:
        row.lesson_id=lesson_row.id
    else:
        db.add(LessonProgress(user_id=user['id'],topic=body.topic,lesson_id=lesson_row.id))
    db.commit()
    return lesson_data

@router.post('/lessons/complete')
async def complete_lesson(body:TopicRequest,user=Depends(current_user),db:Session=Depends(get_db)):
    row=db.query(LessonProgress).filter_by(user_id=user['id'],topic=body.topic).first()
    if not row: raise HTTPException(404,'Generate the lesson before marking it practiced.')
    row.completed=1;db.commit();return {"topic":row.topic,"completed":True}

@router.get('/progress/overview')
async def overview(user=Depends(current_user),db:Session=Depends(get_db)):
    items=db.query(Assessment).filter_by(user_id=user['id'],).filter(Assessment.overall_score.isnot(None)).order_by(desc(Assessment.created_at)).all()
    scores=[i.overall_score for i in items]
    week_ago=datetime.now(timezone.utc)-timedelta(days=7)
    week_scores=[i.overall_score for i in items if i.created_at and utc_datetime(i.created_at)>=week_ago]
    lessons_count=db.query(LessonProgress).filter_by(user_id=user['id'],completed=1).count()
    practiced={utc_datetime(i.created_at).date() for i in items if i.created_at}
    utc_today=datetime.now(timezone.utc).date()
    cursor=utc_today if utc_today in practiced else utc_today-timedelta(days=1)
    streak=0
    while cursor in practiced:
        streak+=1;cursor-=timedelta(days=1)
    latest_task=db.query(DailyTask).filter_by(user_id=user['id'],completed=0).order_by(desc(DailyTask.created_at)).first()
    tasks_completed=db.query(DailyTask).filter_by(user_id=user['id'],completed=1).count()
    feedback=items[0].feedback if items else {}
    recommendations=feedback.get('recommendations',[]) if isinstance(feedback,dict) else []
    return {"current_score":scores[0] if scores else None,"weekly_average":round(sum(week_scores)/len(week_scores)) if week_scores else None,"streak":streak,"lessons_completed":lessons_count,"tasks_completed":tasks_completed,"recommended_task":latest_task.title if latest_task else (recommendations[0] if recommendations else None),"skills":items[0].skill_scores if items else {}}

@router.get('/progress/history')
async def history(user=Depends(current_user),db:Session=Depends(get_db)):
    items=db.query(Assessment).filter_by(user_id=user['id']).filter(Assessment.overall_score.isnot(None)).order_by(desc(Assessment.created_at)).limit(100).all()
    return [{"id":i.id,"overall_score":i.overall_score,"created_at":i.created_at,"skill_scores":i.skill_scores} for i in items]

@router.get('/progress/skills')
async def skill_history(user=Depends(current_user),db:Session=Depends(get_db)):
    rows=db.query(AssessmentResponse).filter_by(user_id=user['id']).order_by(desc(AssessmentResponse.created_at)).limit(100).all()
    return [{"created_at":r.created_at,"skill_scores":r.skill_scores} for r in rows]

@router.get('/lessons/history')
async def lesson_history(user=Depends(current_user),db:Session=Depends(get_db)):
    rows=db.query(LessonProgress).filter_by(user_id=user['id']).order_by(desc(LessonProgress.updated_at)).all()
    return [{"topic":r.topic,"completed":bool(r.completed),"updated_at":r.updated_at} for r in rows]

@router.get('/roleplay/history')
async def roleplay_history(user=Depends(current_user),db:Session=Depends(get_db)):
    rows=db.query(Roleplay).filter_by(user_id=user['id']).order_by(desc(Roleplay.created_at)).limit(50).all()
    return [{"id":r.id,"scenario":r.scenario,"messages":r.messages,"created_at":r.created_at} for r in rows]

@router.get('/progress/weekly-report')
async def weekly_report(user=Depends(current_user),db:Session=Depends(get_db)):
    today=datetime.now(timezone.utc).date()
    monday=today-timedelta(days=today.weekday())
    week_start=datetime.combine(monday,datetime.min.time(),tzinfo=timezone.utc)
    saved=db.query(WeeklyReport).filter_by(user_id=user['id'],week_start=week_start).first()
    items=db.query(Assessment).filter_by(user_id=user['id']).filter(Assessment.created_at>=week_start,Assessment.overall_score.isnot(None)).order_by(desc(Assessment.created_at)).all()
    if not items:
        if saved: db.delete(saved);db.commit()
        return {"message":"Complete an assessment to generate your personal report.","assessments":[]}
    if saved and saved.created_at and utc_datetime(items[0].created_at)<=utc_datetime(saved.created_at):
        return saved.report
    report=await generate_weekly_report([{"score":i.overall_score,"skills":i.skill_scores,"feedback":i.feedback} for i in items])
    report['average_score']=round(sum(i.overall_score for i in items)/len(items))
    maxima={"grammar":20,"vocabulary":15,"clarity":20,"professionalism":20,"fluency":15,"relevance":10}
    skill_avgs={key:sum((i.skill_scores or {}).get(key,0) for i in items)/len(items)/maximum for key,maximum in maxima.items()}
    report['best_skill']=max(skill_avgs,key=skill_avgs.get) if skill_avgs else ''
    report['weakest_skill']=min(skill_avgs,key=skill_avgs.get) if skill_avgs else ''
    if saved: saved.report=report
    else: db.add(WeeklyReport(user_id=user['id'],week_start=week_start,report=report))
    db.commit()
    return report

@router.get('/api/progress/me')
async def weekly_report_for_session(user=Depends(current_user),db:Session=Depends(get_db)):
    return await weekly_report(user=user,db=db)

@router.get('/api/progress/{email}')
async def weekly_report_for_email(email:str,user=Depends(current_user),db:Session=Depends(get_db)):
    profile=db.query(Profile).filter_by(user_id=user['id']).first()
    if not profile or profile.email.strip().lower()!=email.strip().lower():
        raise HTTPException(404,'Progress not found for this account.')
    return await weekly_report(user=user,db=db)

@router.get('/tasks/today')
async def tasks(user=Depends(current_user),db:Session=Depends(get_db)):
    items=db.query(DailyTask).filter_by(user_id=user['id']).order_by(desc(DailyTask.created_at)).limit(10).all()
    return [{"id":t.id,"title":t.title,"completed":bool(t.completed)} for t in items]

@router.get('/api/tasks/daily')
async def daily_tasks(user=Depends(current_user),db:Session=Depends(get_db)):
    start,end=utc_day_bounds()
    items=db.query(DailyTask).filter(DailyTask.user_id==user['id'],DailyTask.created_at>=start,DailyTask.created_at<end).order_by(desc(DailyTask.created_at)).all()
    return [{"id":t.id,"title":t.title,"completed":bool(t.completed)} for t in items]

@router.post('/tasks/generate')
@router.post('/api/tasks/daily')
async def generate_tasks(user=Depends(current_user),db:Session=Depends(get_db)):
    start,end=utc_day_bounds()
    existing=db.query(DailyTask).filter(DailyTask.user_id==user['id'],DailyTask.created_at>=start,DailyTask.created_at<end).order_by(desc(DailyTask.created_at)).all()
    if existing: return [{"id":t.id,"title":t.title,"completed":bool(t.completed)} for t in existing]
    recent=db.query(Assessment).filter_by(user_id=user['id']).filter(Assessment.overall_score.isnot(None)).order_by(desc(Assessment.created_at)).first()
    if not recent: raise HTTPException(400,'Complete an assessment first so tasks can match your needs.')
    result=await generate_daily_tasks(recent.feedback)
    rows=[]
    for title in result[:3]:
        item=DailyTask(user_id=user['id'],title=str(title)[:240]);db.add(item);rows.append(item)
    db.commit()
    return [{"id":t.id,"title":t.title,"completed":False} for t in rows]

@router.post('/tasks/{task_id}/complete')
async def complete_task(task_id:int,user=Depends(current_user),db:Session=Depends(get_db)):
    item=db.query(DailyTask).filter_by(id=task_id,user_id=user['id']).first()
    if not item: raise HTTPException(404,'Task not found.')
    item.completed=1;db.commit();return {"id":item.id,"completed":True}

@router.post('/roleplay/start')
async def start_roleplay(user=Depends(current_user),db:Session=Depends(get_db)):
    scenario=await generate_roleplay_scenario()
    item=Roleplay(user_id=user['id'],scenario=scenario['scenario'],messages=[{"role":"partner","text":scenario['opening_line']}])
    db.add(item);db.flush();db.add(RoleplayMessage(roleplay_id=item.id,user_id=user['id'],speaker='partner',text=scenario['opening_line']))
    db.commit();db.refresh(item)
    return {"id":item.id,"scenario":item.scenario,"messages":item.messages}

@router.post('/roleplay/{session_id}/message')
async def roleplay_message(session_id:int,body:SubmitAnswer,user=Depends(current_user),db:Session=Depends(get_db)):
    item=db.query(Roleplay).filter_by(id=session_id,user_id=user['id']).first()
    if not item: raise HTTPException(404,'Roleplay session not found.')
    convo=item.messages or [];convo.append({"role":"mentor","text":body.answer})
    reply=await generate_roleplay_reply(item.scenario,convo)
    feedback=await evaluate(body.answer,item.scenario)
    convo.append({"role":"partner","text":reply['reply']});item.messages=convo
    db.add(RoleplayMessage(roleplay_id=item.id,user_id=user['id'],speaker='mentor',text=body.answer,evaluation=feedback))
    db.add(RoleplayMessage(roleplay_id=item.id,user_id=user['id'],speaker='partner',text=reply['reply']))
    db.commit()
    return {"messages":convo,"feedback":feedback}

@router.post('/api/roleplay/turn')
async def roleplay_turn(body:RoleplayTurnRequest,user=Depends(current_user),db:Session=Depends(get_db)):
    return await roleplay_message(body.session_id,SubmitAnswer(answer=body.answer),user=user,db=db)
