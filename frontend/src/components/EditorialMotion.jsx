import { createPortal } from 'react-dom';
import { useEffect, useId, useRef, useState } from 'react';
import { ArrowLeft, ArrowRight, Check, ChevronDown, Sparkles } from 'lucide-react';
import { Link, useLocation } from 'react-router-dom';
import './EditorialMotion.css';

const rubric = [
  { key: 'grammar', label: 'Grammar & sentence formation', max: 20, note: 'Structure, agreement and sentence control' },
  { key: 'vocabulary', label: 'Vocabulary', max: 15, note: 'Precision and range of word choice' },
  { key: 'clarity', label: 'Clarity', max: 20, note: 'Ideas that are easy to follow' },
  { key: 'professionalism', label: 'Professional & polite tone', max: 20, note: 'Respectful, workplace-ready language' },
  { key: 'fluency', label: 'Fluency & sentence flow', max: 15, note: 'Natural rhythm and connected thoughts' },
  { key: 'relevance', label: 'Relevance & completeness', max: 10, note: 'A complete response to the prompt' },
];

export function VenomLink({ to, className = '', children, ...props }) {
  const ref = useRef(null);
  const move = event => {
    if (event.pointerType === 'touch' || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    const bounds = ref.current?.getBoundingClientRect();
    if (!bounds) return;
    ref.current.style.setProperty('--mx', `${event.clientX - bounds.left}px`);
    ref.current.style.setProperty('--my', `${event.clientY - bounds.top}px`);
  };
  return <Link ref={ref} to={to} className={`button venom-button ${className}`} onPointerMove={move} {...props}><span>{children}</span><i aria-hidden="true"/><b aria-hidden="true"/></Link>;
}

export function BeforeAfterComparison() {
  const [polished, setPolished] = useState(false);
  return <section className="editorial-compare" aria-labelledby="compare-heading">
    <div className="compare-intro"><p className="eyebrow">A SMALL SHIFT IN WORDS</p><h2 id="compare-heading">Keep the message.<br/><em>Change how it lands.</em></h2><p className="muted">Practise clear, respectful phrasing for the moments that matter.</p></div>
    <div className={`compare-board ${polished ? 'is-polished' : ''}`}>
      <div className="compare-index"><span>01</span><span>MENTORING MOMENT</span></div>
      <div className="compare-copy" aria-live="polite"><small>{polished ? 'A clearer approach' : 'A first draft'}</small><blockquote>{polished ? '“Let’s look at another approach together. I can walk through an example.”' : '“You should do this. It is wrong.”'}</blockquote></div>
      <button type="button" className="compare-toggle" onClick={() => setPolished(value => !value)} aria-pressed={polished}><span>{polished ? 'Show the first draft' : 'See a clearer version'}</span><ArrowRight size={16}/></button>
      <div className="compare-meter" aria-hidden="true"><i/></div>
    </div>
  </section>;
}

export function ExplodedRubric({ scores = {}, title = 'Six lenses. One useful picture.', compact = false }) {
  const [active, setActive] = useState('clarity');
  const selected = rubric.find(item => item.key === active) || rubric[0];
  return <section className={`exploded-rubric ${compact ? 'is-compact' : ''}`} aria-label="Communication evaluation rubric">
    <div className="exploded-heading"><div><p className="eyebrow">THE COMMUNICATION RUBRIC</p><h2>{title}</h2></div><span className="rubric-total">100 <small>POINTS</small></span></div>
    <div className="rubric-stage">
      <div className="rubric-stack" role="list" aria-label="Select a rubric dimension">{rubric.map((item, index) => {
        const score = scores?.[item.key];
        return <button type="button" role="listitem" key={item.key} className={`rubric-slice ${active === item.key ? 'is-active' : ''}`} style={{ '--slice': index, '--slice-shift': `${index * 2}px` }} onClick={() => setActive(item.key)} aria-pressed={active === item.key}>
          <span className="slice-number">0{index + 1}</span><span className="slice-name">{item.label}</span><span className="slice-points">{score == null ? '—' : score}<small>/{item.max}</small></span>
        </button>;
      })}</div>
      <aside className="rubric-note" aria-live="polite"><span className="note-mark"><Sparkles size={16}/></span><small>IN FOCUS · {selected.max} POINTS</small><h3>{selected.label}</h3><p>{selected.note}</p><div className="rubric-progress"><i style={{ '--score': scores?.[selected.key] == null ? '0%' : `${Math.max(0, Math.min(100, scores[selected.key] / selected.max * 100))}%` }}/></div><span className="fineprint">Scores reflect language in this response only.</span></aside>
    </div>
  </section>;
}

export function SpiralGallery({ items = [], title = 'Choose a place to begin' }) {
  const [active, setActive] = useState(0);
  if (!items.length) return null;
  const move = direction => setActive(index => (index + direction + items.length) % items.length);
  return <section className="spiral-gallery" aria-label={title}>
    <div className="spiral-heading"><div><p className="eyebrow">A PRACTICE LIBRARY</p><h2>{title}</h2></div><div className="spiral-controls"><button type="button" aria-label="Previous topic" onClick={() => move(-1)}><ArrowLeft size={17}/></button><span>{String(active + 1).padStart(2, '0')} <i>/</i> {String(items.length).padStart(2, '0')}</span><button type="button" aria-label="Next topic" onClick={() => move(1)}><ArrowRight size={17}/></button></div></div>
    <div className="spiral-track">{items.map((item, index) => {
      const distance = (index - active + items.length) % items.length;
      const offset = distance > items.length / 2 ? distance - items.length : distance;
      return <button type="button" key={item.title || item} className={`spiral-tile ${index === active ? 'is-active' : ''}`} style={{ '--offset': offset, '--distance': Math.abs(offset), '--tile-index': index, '--tile-x': `${offset * 105}px`, '--tile-mobile-x': `${offset * 48}px`, '--tile-y': `${Math.abs(offset) * 12}px`, '--tile-rotation': `${offset * -12}deg`, '--tile-scale': 1 - Math.min(Math.abs(offset), 3) * .1, '--tile-opacity': 1 - Math.min(Math.abs(offset), 4) * .18, '--tile-z': 10 - Math.abs(offset) }} onClick={() => setActive(index)} aria-pressed={index === active} tabIndex={Math.abs(offset) > 2 ? -1 : 0}>
        <span className="tile-number">{String(index + 1).padStart(2, '0')}</span><span className="tile-title">{item.title || item}</span><span className="tile-caption">{item.caption || 'A short practice for real conversations'}</span><span className="tile-open"><ArrowRight size={16}/></span>
      </button>;
    })}</div>
    <div className="spiral-current" aria-live="polite"><span className="current-rule"/><span>NOW EXPLORING</span><strong>{items[active].title || items[active]}</strong></div>
  </section>;
}

export function ImageAccordion({ items = [] }) {
  const [active, setActive] = useState(0);
  return <div className="image-accordion" role="list" aria-label="Communication scenarios">{items.map((item, index) => <article role="listitem" key={item.title} className={`accordion-panel ${active === index ? 'is-open' : ''}`} style={{ '--panel-index': index }}>
    <button type="button" className="accordion-trigger" onClick={() => setActive(active === index ? -1 : index)} aria-expanded={active === index} aria-controls={`scenario-${index}`}>
      <span className="accordion-number">0{index + 1}</span><span className="accordion-title">{item.title}</span><ChevronDown size={18}/>
    </button>
    <div className="accordion-body" id={`scenario-${index}`} aria-hidden={active !== index}><div><p>{item.copy}</p><span className="accordion-tag">{item.tag}</span></div></div>
  </article>)}</div>;
}

export function ParticlePortrait() {
  const particles = Array.from({ length: 20 }, (_, index) => ({
    x: `${8 + ((index * 37) % 84)}%`,
    y: `${7 + ((index * 53) % 84)}%`,
    delay: `${(index % 7) * -.43}s`,
    size: `${2 + (index % 3)}px`,
  }));
  return <div className="portrait particle-portrait" aria-hidden="true">
    <div className="face"><span className="eye left-eye"/><span className="eye right-eye"/><span className="smile"/></div>
    {particles.map((particle, index) => <i key={index} style={{ '--particle-x': particle.x, '--particle-y': particle.y, '--particle-delay': particle.delay, '--particle-size': particle.size }}/>)}
  </div>;
}

export function LiquidDistortion({ className = '' }) {
  const reactId = useId().replace(/:/g, '');
  return <svg className={`liquid-distortion ${className}`} viewBox="0 0 420 260" preserveAspectRatio="xMidYMid meet" aria-hidden="true">
    <defs><filter id={`liquid-${reactId}`} x="-20%" y="-20%" width="140%" height="140%"><feTurbulence type="fractalNoise" baseFrequency=".018 .03" numOctaves="2" seed="12"/><feDisplacementMap in="SourceGraphic" scale="15"/></filter><linearGradient id={`liquid-fill-${reactId}`} x1="0" x2="1" y1="0" y2="1"><stop stopColor="#FF3D8B" stopOpacity=".32"/><stop offset="1" stopColor="#6d7fff" stopOpacity=".08"/></linearGradient></defs>
    <path className="liquid-shape" filter={`url(#liquid-${reactId})`} fill={`url(#liquid-fill-${reactId})`} d="M70 128C45 45 137 18 211 48c65-31 166-5 145 75 31 68-34 115-114 101-72 42-192 11-172-55Z"/>
  </svg>;
}

export function ParallaxCard({ as: Element = 'div', className = '', children, ...props }) {
  const ref = useRef(null);
  useEffect(() => {
    const element = ref.current; const reduced = window.matchMedia('(prefers-reduced-motion: reduce)');
    if (!element || reduced.matches) return undefined;
    let rect = null; let frame = 0; let px = 0; let py = 0;
    const reset = () => { if (frame) cancelAnimationFrame(frame); frame = requestAnimationFrame(() => { element.style.setProperty('--tilt-x', '0deg'); element.style.setProperty('--tilt-y', '0deg'); frame = 0; }); };
    const enter = event => { if (event.pointerType === 'touch') return; rect = element.getBoundingClientRect(); };
    const move = event => { if (!rect || event.pointerType === 'touch') return; px = (event.clientX - rect.left) / rect.width - .5; py = (event.clientY - rect.top) / rect.height - .5; if (!frame) frame = requestAnimationFrame(() => { element.style.setProperty('--tilt-x', `${-py * 1.1}deg`); element.style.setProperty('--tilt-y', `${px * 1.4}deg`); frame = 0; }); };
    const leave = () => { rect = null; reset(); };
    const reducedChanged = event => { if (event.matches) leave(); };
    element.addEventListener('pointerenter', enter, { passive: true }); element.addEventListener('pointermove', move, { passive: true }); element.addEventListener('pointerleave', leave, { passive: true }); reduced.addEventListener?.('change', reducedChanged);
    return () => { element.removeEventListener('pointerenter', enter); element.removeEventListener('pointermove', move); element.removeEventListener('pointerleave', leave); reduced.removeEventListener?.('change', reducedChanged); if (frame) cancelAnimationFrame(frame); element.style.removeProperty('--tilt-x'); element.style.removeProperty('--tilt-y'); };
  }, []);
  return <Element ref={ref} className={`parallax-card ${className}`} {...props}>{children}</Element>;
}

function ParallaxTargets({ selector, pathname }) {
  useEffect(() => {
    const elements = [...document.querySelectorAll(selector)];
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)');
    const frames = new Map();
    const boundsByElement = new WeakMap();
    const reset = element => {
      const frame = frames.get(element);
      if (frame) cancelAnimationFrame(frame);
      frames.delete(element);
      element.style.setProperty('--tilt-x', '0deg');
      element.style.setProperty('--tilt-y', '0deg');
    };
    const onEnter = event => {
      if (event.pointerType !== 'touch' && !reduced.matches) boundsByElement.set(event.currentTarget, event.currentTarget.getBoundingClientRect());
    };
    const onMove = event => {
      const element = event.currentTarget;
      const bounds = boundsByElement.get(element);
      if (!bounds || event.pointerType === 'touch' || reduced.matches || frames.has(element)) return;
      const { clientX, clientY } = event;
      frames.set(element, requestAnimationFrame(() => {
        element.style.setProperty('--tilt-x', `${-((clientY - bounds.top) / bounds.height - .5) * 1.1}deg`);
        element.style.setProperty('--tilt-y', `${((clientX - bounds.left) / bounds.width - .5) * 1.4}deg`);
        frames.delete(element);
      }));
    };
    const onLeave = event => {
      boundsByElement.delete(event.currentTarget);
      reset(event.currentTarget);
    };
    const onPreferenceChange = event => {
      if (event.matches) elements.forEach(reset);
    };
    elements.forEach(element => {
      element.classList.add('parallax-target');
      element.addEventListener('pointerenter', onEnter, { passive: true });
      element.addEventListener('pointermove', onMove, { passive: true });
      element.addEventListener('pointerleave', onLeave, { passive: true });
    });
    reduced.addEventListener?.('change', onPreferenceChange);
    return () => {
      reduced.removeEventListener?.('change', onPreferenceChange);
      elements.forEach(element => {
        element.removeEventListener('pointerenter', onEnter);
        element.removeEventListener('pointermove', onMove);
        element.removeEventListener('pointerleave', onLeave);
        reset(element);
        element.classList.remove('parallax-target');
      });
    };
  }, [selector, pathname]);
  return null;
}

export function EditorialMotionLayer() {
  const { pathname } = useLocation();
  const [mounts, setMounts] = useState({});
  const [scores, setScores] = useState({});
  useEffect(() => {
    const next = {};
    const hosts = [];
    const classes = [];
    const add = (key, selector, beforeSelector) => {
      const target = document.querySelector(selector);
      if (!target) return;
      const host = document.createElement('div');
      host.className = `editorial-mount editorial-${key}-mount`;
      const before = beforeSelector ? target.querySelector(beforeSelector) : null;
      target.insertBefore(host, before || null);
      next[key] = host;
      hosts.push(host);
    };
    const mark = (selector, className) => {
      const element = document.querySelector(selector);
      if (!element) return;
      element.classList.add(className);
      classes.push([element, className]);
    };

    if (pathname === '/') {
      add('hero', '.hero-art');
      add('hero-cta', '.hero-copy .row', '.quiet-link');
      add('comparison', '.transform-section');
      add('gallery', '.module-section', '.spiral-stage');
      mark('.hero-art', 'editorial-hero-art');
      mark('.hero-copy .row > .button', 'editorial-legacy-hidden');
      mark('.transform-section', 'editorial-home-transform');
      mark('.module-section', 'editorial-home-modules');
    } else if (pathname === '/dashboard') {
      add('rubric', '.stats-grid');
    } else if (pathname === '/learn') {
      add('accordion', '.app-page', '.lesson-layout');
    }
    setMounts(next);
    if (pathname === '/dashboard') {
      const readScores = () => {
        const keys = { Grammar: 'grammar', Vocabulary: 'vocabulary', Clarity: 'clarity', 'Professional tone': 'professionalism' };
        const values = {};
        document.querySelectorAll('.skill-line').forEach(row => {
          const label = row.querySelector(':scope > span:first-child')?.textContent?.trim();
          const value = Number.parseInt(row.querySelector('small')?.textContent || '', 10);
          if (keys[label] && Number.isFinite(value)) values[keys[label]] = value;
        });
        setScores(current => Object.keys(values).length === Object.keys(current).length
          && Object.keys(values).every(key => values[key] === current[key]) ? current : values);
      };
      readScores();
      const observer = new MutationObserver(readScores);
      const page = document.querySelector('.app-page');
      if (page) observer.observe(page, { childList: true, subtree: true, characterData: true });
      return () => {
        observer.disconnect();
        hosts.forEach(host => host.remove());
        classes.forEach(([element, className]) => element.classList.remove(className));
      };
    }
    return () => {
      hosts.forEach(host => host.remove());
      classes.forEach(([element, className]) => element.classList.remove(className));
    };
  }, [pathname]);

  const portals = [];
  if (mounts.hero) portals.push(createPortal(<><LiquidDistortion className="hero-liquid"/><ParticlePortrait/></>, mounts.hero, 'hero'));
  if (mounts['hero-cta']) portals.push(createPortal(<VenomLink to="/login">Start your journey <ArrowRight size={17}/></VenomLink>, mounts['hero-cta'], 'hero-cta'));
  if (mounts.comparison) portals.push(createPortal(<BeforeAfterComparison/>, mounts.comparison, 'comparison'));
  if (mounts.gallery) portals.push(createPortal(<SpiralGallery items={['Grammar', 'Sentence formation', 'Vocabulary', 'Fluency', 'Professional communication', 'Polite communication', 'Explain technical ideas', 'Student communication']} title="Words for every moment"/>, mounts.gallery, 'gallery'));
  if (mounts.rubric) portals.push(createPortal(<ExplodedRubric scores={scores} compact title="Six skills, one clear picture"/>, mounts.rubric, 'rubric'));
  if (mounts.accordion) portals.push(createPortal(<ImageAccordion items={[
    { title: 'Giving kind feedback', copy: 'Name what is working, then offer one specific next step in a supportive tone.', tag: 'Mentoring moment' },
    { title: 'Explaining a hard idea', copy: 'Start with a familiar example, use short sentences, and check what needs more detail.', tag: 'Clear communication' },
    { title: 'Working through a disagreement', copy: 'Acknowledge the other view and invite a practical way to explore the difference together.', tag: 'Team conversation' },
  ]}/>, mounts.accordion, 'accordion'));
  return <>{portals}<ParallaxTargets selector=".app-page .stat-card, .profile-card" pathname={pathname}/></>;
}
