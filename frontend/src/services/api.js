import { supabase } from './supabase';
const configuredBase = import.meta.env.VITE_API_URL?.trim();
const base = (configuredBase || (import.meta.env.DEV ? 'http://127.0.0.1:8001' : '')).replace(/\/+$/, '');
const assessmentPaths = new Set(['/assessments/today', '/api/assessments/daily']);

function normalizeAssessment(value) {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return value;
  const questions = Array.isArray(value.questions)
    ? value.questions.map(question => {
      if (typeof question === 'string') return { prompt: question.trim(), instructions: '' };
      if (!question || typeof question !== 'object') return null;
      const prompt = typeof question.prompt === 'string' ? question.prompt.trim() : '';
      return prompt ? { ...question, prompt } : null;
    }).filter(Boolean)
    : [];
  const prompt = typeof value.prompt === 'string' ? value.prompt.trim() : '';
  if (!questions.length && prompt) questions.push({ prompt, instructions: value.instructions || '' });
  return { ...value, questions };
}

export async function api(path, options = {}) {
  if (!base) throw new Error('MentorSpeak API is not configured for this deployment. Set VITE_API_URL to the backend HTTPS URL.');
  const { data: { session } = {} } = supabase ? await supabase.auth.getSession() : {};
  const guestToken = !session?.access_token ? window.localStorage.getItem('mentorspeak_guest_token') : null;
  const accessToken = session?.access_token || guestToken;
  const headers = { ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}), ...options.headers };
  if (options.body && !(options.body instanceof FormData) && !headers['Content-Type']) headers['Content-Type'] = 'application/json';
  let response;
  try { response = await fetch(`${base}${path}`, { ...options, headers }); }
  catch (error) { throw new Error(`Cannot reach the MentorSpeak API at ${base}. Check that the backend is available and CORS_ORIGINS includes this frontend URL. ${error.message}`); }
  if (response.status === 401) {
    if (session?.access_token && supabase) await supabase.auth.signOut();
    if (guestToken) {
      window.localStorage.removeItem('mentorspeak_guest_token');
      window.dispatchEvent(new CustomEvent('mentorspeak-auth-change', { detail: null }));
    }
  }
  if (response.status === 204) return null;
  const contentType = response.headers.get('content-type') || '';
  let body = null;
  if (contentType.includes('application/json')) {
    try { body = await response.json(); }
    catch { throw new Error('The MentorSpeak API returned malformed JSON. Please retry.'); }
  } else if (response.ok) {
    throw new Error(`The MentorSpeak API returned a non-JSON response. Check that VITE_API_URL points to the backend, not the frontend.`);
  }
  if (!response.ok) throw new Error(body?.detail || `The request could not be completed (HTTP ${response.status}).`);
  if (assessmentPaths.has(path)) return normalizeAssessment(body);
  return body;
}
