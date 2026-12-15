import asyncio
from types import SimpleNamespace
import pytest
from fastapi.security import HTTPAuthorizationCredentials
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.auth import current_user
from app.core.config import settings, validate_production_settings
from app.database.session import Base, get_db
from app.main import app
from app.models.records import Assessment, Profile


@pytest.fixture
def client():
    engine=create_engine("sqlite://",connect_args={"check_same_thread":False},poolclass=StaticPool)
    TestingSession=sessionmaker(bind=engine,autoflush=False,autocommit=False)
    Base.metadata.create_all(engine)
    def override_db():
        db=TestingSession()
        try: yield db
        finally: db.close()
    app.dependency_overrides[get_db]=override_db
    app.dependency_overrides[current_user]=lambda:{"id":"mentor-a","email":None,"is_anonymous":True}
    with TestClient(app) as test_client: yield test_client,TestingSession
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()


def test_health_and_auth_required():
    with TestClient(app) as unauthenticated:
        health=unauthenticated.get("/health")
        assert health.status_code==200
        assert health.json()["status"]=="ok"
        assert health.json()["database"]=="connected"
        assert unauthenticated.get("/progress/history").status_code==401


def test_production_settings_reject_ephemeral_or_incomplete_deployment(monkeypatch):
    monkeypatch.setattr(settings,"app_env","production")
    monkeypatch.setattr(settings,"supabase_url","")
    monkeypatch.setattr(settings,"supabase_anon_key","")
    monkeypatch.setattr(settings,"gemini_api_key","")
    monkeypatch.setattr(settings,"database_url","sqlite:///./mentorspeak.db")
    monkeypatch.setattr(settings,"cors_origins","http://localhost:5174")
    with pytest.raises(RuntimeError) as error:
        validate_production_settings()
    message=str(error.value)
    for required in ("SUPABASE_URL","SUPABASE_ANON_KEY","GEMINI_API_KEY","DATABASE_URL","CORS_ORIGINS"):
        assert required in message


def test_production_settings_accept_hosted_services(monkeypatch):
    monkeypatch.setattr(settings,"app_env","production")
    monkeypatch.setattr(settings,"supabase_url","https://project.supabase.co")
    monkeypatch.setattr(settings,"supabase_anon_key","public-anon-key")
    monkeypatch.setattr(settings,"gemini_api_key","configured-backend-key")
    monkeypatch.setattr(settings,"database_url","postgresql://app@db.example.test/app")
    monkeypatch.setattr(settings,"cors_origins","https://app.example.test, https://preview.example.test/")
    assert validate_production_settings() is None


def test_supabase_anonymous_user_needs_no_email_claim(monkeypatch):
    import app.core.auth as auth
    class FakeClient:
        async def __aenter__(self): return self
        async def __aexit__(self,*_args): return None
        async def get(self,*_args,**_kwargs):
            return SimpleNamespace(status_code=200,json=lambda:{"id":"anonymous-user","email":None,"is_anonymous":True})
    monkeypatch.setattr(auth.settings,"supabase_url","https://project.supabase.co")
    monkeypatch.setattr(auth.settings,"supabase_anon_key","public-key")
    monkeypatch.setattr(auth.httpx,"AsyncClient",lambda **_kwargs:FakeClient())
    credentials=HTTPAuthorizationCredentials(scheme="Bearer",credentials="session-token")
    user=asyncio.run(auth.current_user(credentials))
    assert user=={"id":"anonymous-user","email":None,"is_anonymous":True}


def test_local_guest_login_profile_refresh_and_logout(client,monkeypatch):
    import app.core.config as config
    test_client,TestingSession=client
    monkeypatch.setattr(config.settings,"supabase_url","")
    monkeypatch.setattr(config.settings,"supabase_anon_key","")
    app.dependency_overrides.pop(current_user,None)
    invalid=test_client.post('/auth/guest',json={"name":"Mentor One","email":"not-an-email"})
    assert invalid.status_code==422
    created=test_client.post('/auth/guest',json={"name":"Mentor One","email":"One@example.test"})
    assert created.status_code==200
    account=created.json()
    assert account['profile']['email']=='one@example.test'
    headers={"Authorization":f"Bearer {account['access_token']}"}
    restored=test_client.get('/auth/me',headers=headers)
    assert restored.status_code==200
    assert restored.json()['id']==account['profile']['id']
    assert restored.json()['name']=='Mentor One'
    assert test_client.post('/auth/logout',headers=headers).json()=={"signed_out":True}
    assert test_client.get('/auth/me',headers=headers).status_code==401
    second=test_client.post('/auth/guest',json={"name":"Mentor Two","email":"one@example.test"}).json()
    assert second['profile']['id']!=account['profile']['id']
    assert second['profile']['email']==account['profile']['email']
    test_client.post('/auth/logout',headers={"Authorization":f"Bearer {second['access_token']}"})
    db=TestingSession()
    assert db.query(Profile).filter_by(user_id=account['profile']['id']).count()==1
    db.close()


def test_private_assessment_isolated_by_owner(client):
    test_client,TestingSession=client
    db=TestingSession()
    row=Assessment(user_id="mentor-b",prompt="private prompt")
    db.add(row);db.commit();db.refresh(row)
    response=test_client.get(f"/assessments/{row.id}")
    assert response.status_code==404
    db.close()


def test_other_user_cannot_delete_assessment(client):
    test_client,TestingSession=client
    db=TestingSession()
    row=Assessment(user_id="mentor-b",prompt="private prompt")
    db.add(row);db.commit();db.refresh(row);assessment_id=row.id
    response=test_client.delete(f"/assessments/{assessment_id}")
    assert response.status_code==404
    assert db.query(Assessment).filter_by(id=assessment_id).count()==1
    db.close()


def test_progress_only_contains_current_user_rows(client):
    test_client,TestingSession=client
    db=TestingSession()
    db.add(Assessment(user_id="mentor-b",prompt="other mentor prompt",overall_score=90))
    db.add(Assessment(user_id="mentor-a",prompt="my prompt",overall_score=72))
    db.commit();db.close()
    result=test_client.get('/progress/history').json()
    assert len(result)==1
    assert result[0]['overall_score']==72


def test_anonymous_profile_uses_account_id_and_keeps_same_email_separate(client):
    test_client,TestingSession=client
    saved=test_client.put('/auth/profile',json={"name":"Mentor A","email":"same@example.test"})
    assert saved.status_code==200
    assert saved.json()['name']=='Mentor A'
    assert saved.json()['email']=='same@example.test'
    other_profile=Profile(user_id='mentor-b',name='Mentor B',email='same@example.test')
    db=TestingSession()
    db.add(other_profile);db.commit();db.close()
    loaded=test_client.get('/auth/me')
    assert loaded.status_code==200
    assert loaded.json()['id']=='mentor-a'
    assert loaded.json()['name']=='Mentor A'
    db=TestingSession()
    assert db.query(Profile).filter_by(email='same@example.test').count()==2
    db.close()


def test_daily_assessment_is_reused(client,monkeypatch):
    import app.routers.platform as platform
    test_client,_=client
    async def make_assessment(_history):
        return {"prompt":"Explain a concept clearly.","instructions":"Keep it simple.","questions":[{"prompt":"Explain a concept clearly.","instructions":"Keep it simple.","category":"clarity"},{"prompt":"Rephrase a sentence politely.","instructions":"Keep it concise.","category":"professionalism"}]}
    monkeypatch.setattr(platform,'generate_assessment',make_assessment)
    first=test_client.post('/api/assessments/daily',json={})
    second=test_client.post('/api/assessments/daily',json={})
    assert first.status_code==200 and second.status_code==200
    assert first.json()['id']==second.json()['id']
    assert len(first.json()['questions'])==2


def test_api_name_email_session_creates_and_updates_profile(client,monkeypatch):
    import app.core.config as config
    test_client,TestingSession=client
    monkeypatch.setattr(config.settings,'supabase_url','')
    monkeypatch.setattr(config.settings,'supabase_anon_key','')
    app.dependency_overrides.pop(current_user,None)
    created=test_client.post('/api/auth/session',json={'name':'Mentor One','email':'mentor@example.test'})
    assert created.status_code==200
    data=created.json();headers={'Authorization':f"Bearer {data['access_token']}"}
    saved=test_client.post('/api/auth/session',headers=headers,json={'name':'Mentor One Updated','email':'mentor@example.test','focus_areas':['clear explanations']})
    assert saved.status_code==200
    assert saved.json()['profile']['id']==data['profile']['id']
    assert saved.json()['profile']['focus_areas']==['clear explanations']
    db=TestingSession()
    assert db.query(Profile).filter_by(user_id=data['profile']['id']).one().name=='Mentor One Updated'
    db.close()


def test_api_evaluation_saves_owned_attempt_and_weighted_result(client,monkeypatch):
    import app.routers.platform as platform
    test_client,TestingSession=client
    async def fake_evaluate(answer,prompt):
        return {'overall_score':100,'skill_scores':{'grammar':20,'vocabulary':15,'clarity':20,'professionalism':20,'fluency':15,'relevance':10},'strengths':['Clear wording'],'weak_areas':[],'mistakes_identified':[],'corrections':[],'recommendations':['Keep practising']}
    monkeypatch.setattr(platform,'evaluate',fake_evaluate)
    response=test_client.post('/api/evaluate',json={'answer':'I can explain this clearly.'})
    assert response.status_code==200
    assert response.json()['overall_score']==100
    db=TestingSession()
    saved=db.query(Assessment).filter_by(user_id='mentor-a').one()
    assert saved.overall_score==100
    db.close()
