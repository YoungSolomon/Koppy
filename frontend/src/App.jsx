import React, { useEffect, useMemo, useRef, useState } from 'react';
import TextArea from './components/TextArea.jsx';
import JobStatus from './components/JobStatus.jsx';

const API_BASE = import.meta.env.VITE_API_BASE || 'http://localhost:8000';

export default function App() {
  const [master, setMaster] = useState('');
  const [jd, setJd] = useState('');
  const [role, setRole] = useState('Software Engineer Intern');
  const [submitting, setSubmitting] = useState(false);
  const [jobId, setJobId] = useState(null);
  const [job, setJob] = useState(null);
  const pollRef = useRef(null);

  const canSubmit = useMemo(
    () => master.trim().length > 40 && jd.trim().length > 20,
    [master, jd]
  );

  useEffect(() => {
    if (!jobId) return;
    const poll = async () => {
      try {
        const res = await fetch(`${API_BASE}/api/jobs/${jobId}`);
        const data = await res.json();
        setJob(data);
        if (data.status === 'complete' || data.status === 'failed') {
          clearInterval(pollRef.current);
          pollRef.current = null;
        }
      } catch (e) {
        console.error(e);
      }
    };
    poll();
    pollRef.current = setInterval(poll, 1500);
    return () => pollRef.current && clearInterval(pollRef.current);
  }, [jobId]);

  const handleSubmit = async () => {
    setSubmitting(true);
    setJob(null);
    try {
      const res = await fetch(`${API_BASE}/api/resumes/tailored`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          masterText: master,
          jobDescription: jd,
          template: 'jake',
          role,
          userId: 'demo',
          jobTitle: 'Software Engineer',
          company: 'FaceZonGoogAppFlix'
        })
      });
      const data = await res.json();
      if (!data?.jobId) throw new Error('No jobId returned');
      setJobId(data.jobId);
    } catch (e) {
      console.error(e);
      alert('Failed to create job. Is the backend running?');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="container">
      <header className="header">
        <div className="brand">
          <span className="brand-dot"></span>
          ResumeGen
          <small style={{ fontWeight: 500, marginLeft: 8, color: 'var(--muted)' }}>
            RAG-powered resume tailoring
          </small>
        </div>
        <small>Backend: <code>{API_BASE}</code></small>
      </header>

      <div className="card" style={{ marginBottom: 16 }}>
        <div className="grid">
          <div>
            <TextArea
              id="master"
              label="Master Resume (conversational dump)"
              placeholder={`Dump everything: roles, impact, metrics, tech, dates…
Example: At Intuitive Surgical, sped up robotics sim by 35% using C++20 coroutines…`}
              value={master}
              onChange={setMaster}
            />
            <div className="hint">Tip: longer is fine. We’ll chunk and embed it.</div>
          </div>
          <div>
            <TextArea
              id="jd"
              label="Job Description"
              placeholder="Paste the JD here… Required: C++, STL, concurrency, networking; Nice-to-have: Python, FastAPI…"
              value={jd}
              onChange={setJd}
            />
            <div className="hint">We’ll retrieve relevant bullets and generate under Jake’s template.</div>
          </div>
        </div>

        <div className="actions">
          <button className="button" onClick={handleSubmit} disabled={!canSubmit || submitting}>
            {submitting ? 'Submitting…' : 'Yap — Tailor My Resume'}
          </button>
          <button
            className="button secondary"
            onClick={() => {
              setMaster('');
              setJd('');
              setJobId(null);
              setJob(null);
            }}
          >
            Reset
          </button>
        </div>
      </div>

      <JobStatus job={job} />

      <footer className="footer">
        Built with React + Vite. Paste text, press <strong>Yap</strong>, get a link. No account needed for MVP.
      </footer>
    </div>
  );
}
