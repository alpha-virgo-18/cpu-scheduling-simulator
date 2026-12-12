import { ArrowRight, Moon, Sun } from 'lucide-react';
import { useState } from 'react';
import { Link } from 'react-router-dom';
import { LogoMark } from '../components/Brand.jsx';
import DownloadButton from '../components/DownloadButton.jsx';
import FeatureCard from '../components/FeatureCard.jsx';
import Notice from '../components/Notice.jsx';
import { Screenshot } from '../components/Screenshot.jsx';
import WindowShot from '../components/Screenshot.jsx';
import Section from '../components/Section.jsx';
import Seo from '../components/Seo.jsx';
import TechLogo from '../components/TechLogo.jsx';
import {
  formatSize,
  highlights,
  latest,
  product,
  screenshots,
  softwareJsonLd,
  stats,
} from '../data/site.js';
import { AppIcon } from '../lib/icons.jsx';
import { useTheme } from '../lib/theme.jsx';
import styles from './Home.module.css';

const showcase = [
  { name: 'simulation', label: 'Gantt chart & playback' },
  { name: 'mlfq', label: 'MLFQ queues' },
  { name: 'battle', label: 'Algorithm Battle' },
  { name: 'analysis', label: 'Performance' },
  { name: 'sweep', label: 'Quantum sweep' },
];

const featureLinks = [
  {
    id: 'algorithms',
    icon: 'Cpu',
    title: 'Seven algorithms',
    text: 'FCFS, SJF, SRTF, Round Robin, Priority (non-preemptive and preemptive) and MLFQ, with their tie-breaking rules, strengths and weaknesses.',
  },
  {
    id: 'gantt',
    icon: 'PlayCircle',
    title: 'Gantt chart and playback',
    text: 'Zoom, hover and replay a schedule step by step, with the CPU, the ready queue, process states and a transition log.',
  },
  {
    id: 'performance',
    icon: 'GaugeCircle',
    title: 'Performance analysis',
    text: 'Waiting, turnaround and response time, CPU utilisation, throughput and context switches — each with its formula.',
  },
  {
    id: 'fairness',
    icon: 'Scale',
    title: 'Fairness and starvation',
    text: 'Longest wait, waiting-time spread, normalized turnaround, Jain’s index, ⚠ flags and aging with a with / without comparison.',
  },
  {
    id: 'battle',
    icon: 'Swords',
    title: 'Algorithm Battle',
    text: 'All seven algorithms on one workload, with the best value for every metric marked ★.',
  },
  {
    id: 'quantum',
    icon: 'Timer',
    title: 'Quantum sweep',
    text: 'Round Robin for every quantum, with the knee of the curve and the 80 % rule — one click applies the quantum.',
  },
];

const steps = [
  {
    shot: 'processes',
    title: 'Load a workload',
    text: 'Pick one of six sample datasets, generate random processes, import a CSV or type your own.',
  },
  {
    shot: 'algorithms',
    title: 'Choose an algorithm',
    text: 'Select one of seven algorithms and set the quantum, priorities, MLFQ levels, aging or switch cost.',
  },
  {
    shot: 'battle',
    title: 'Watch and compare',
    text: 'Replay the schedule, read the metrics and fairness measures, then run all seven side by side.',
  },
];

const trust = [
  {
    icon: 'FlaskConical',
    title: `${stats[1].value} automated tests`,
    text: 'Hand-calculated algorithm tests, invariants and GUI tests — all passing.',
  },
  {
    icon: 'ListChecks',
    title: `${stats[2].value} cross-checks`,
    text: 'Random workloads give identical schedules in an independent reference scheduler.',
  },
  {
    icon: 'ShieldCheck',
    title: `${stats[3].value} QA checks`,
    text: 'An exploratory QA run drives the real app through 15 scenarios.',
  },
  {
    icon: 'Lock',
    title: 'Local-only data',
    text: 'Accounts and history stay in a database on your PC. No servers.',
  },
  {
    icon: 'EyeOff',
    title: 'No tracking',
    text: 'No telemetry in the app; no cookies or analytics on this website.',
  },
  {
    icon: 'Code2',
    title: 'Open source, MIT',
    text: 'Read, build and change the source code on GitHub.',
  },
];

function Showcase() {
  const { theme: siteTheme } = useTheme();
  const [theme, setTheme] = useState(null);
  const [active, setActive] = useState(showcase[0].name);
  const shownTheme = theme ?? siteTheme;

  return (
    <>
      <div className={styles.showcaseControls}>
        <div className={styles.segment} role="group" aria-label="Screen">
          {showcase.map((item) => (
            <button
              key={item.name}
              type="button"
              aria-pressed={active === item.name}
              className={styles.segmentButton}
              onClick={() => setActive(item.name)}
            >
              {item.label}
            </button>
          ))}
        </div>
        <div className={styles.segment} role="group" aria-label="App theme">
          <button
            type="button"
            aria-pressed={shownTheme === 'light'}
            className={styles.segmentButton}
            onClick={() => setTheme('light')}
          >
            <Sun size={16} aria-hidden="true" /> Light
          </button>
          <button
            type="button"
            aria-pressed={shownTheme === 'dark'}
            className={styles.segmentButton}
            onClick={() => setTheme('dark')}
          >
            <Moon size={16} aria-hidden="true" /> Dark
          </button>
        </div>
      </div>
      <figure className={styles.showcaseFigure}>
        <WindowShot name={active} theme={shownTheme} />
        <figcaption className={styles.showcaseCaption}>{screenshots[active]}.</figcaption>
      </figure>
    </>
  );
}

export default function Home() {
  return (
    <>
      <Seo path="/" />
      <script type="application/ld+json">{JSON.stringify(softwareJsonLd())}</script>

      <section className={styles.hero} aria-labelledby="hero-title">
        <div className={`container ${styles.heroGrid}`}>
          <div className={`${styles.heroText} reveal`}>
            <div className={styles.productLine}>
              <LogoMark size={56} />
              <span className={styles.badges}>
                <span className={styles.badge}>
                  <TechLogo name="windows" size={14} /> Windows 10 / 11
                </span>
                <span className={styles.badge}>Free · MIT</span>
              </span>
            </div>
            <h1 id="hero-title" className={styles.heroTitle}>
              {product.name}
            </h1>
            <p className={styles.heroLead}>
              Learn CPU scheduling by watching it happen: run FCFS, SJF, SRTF, Round Robin, Priority
              and MLFQ on the same processes and compare every result.
            </p>
            <div className={styles.heroActions}>
              <DownloadButton showMeta={false} />
              <Link to="/features" className={`btn btn-lg ${styles.secondaryCta}`}>
                Explore features <ArrowRight size={18} aria-hidden="true" />
              </Link>
            </div>
            <p className={styles.heroMeta}>
              Version {latest.version} · {formatSize(latest.sizeBytes)} · Windows 10/11, 64-bit · no
              administrator rights
            </p>
            <p className={styles.heroFoot}>
              Educational simulation — it does not change your real Windows scheduler.
            </p>
          </div>
          <div className={`${styles.heroShot} reveal`}>
            <WindowShot
              name="simulation"
              eager
              sizes="(min-width: 1200px) 640px, (min-width: 1024px) 52vw, 100vw"
            />
          </div>
        </div>
      </section>

      <section className={styles.highlights} aria-labelledby="highlights-title">
        <h2 id="highlights-title" className="visually-hidden">
          Highlights
        </h2>
        <div className="container">
          <ul className={styles.highlightGrid}>
            {highlights.map((item) => {
              return (
                <li key={item.title} className={styles.highlight}>
                  <span className={styles.highlightIcon} aria-hidden="true">
                    <AppIcon name={item.icon} size={22} strokeWidth={1.9} />
                  </span>
                  <div>
                    <h3 className={styles.highlightTitle}>{item.title}</h3>
                    <p className={styles.highlightText}>{item.text}</p>
                  </div>
                </li>
              );
            })}
          </ul>
        </div>
      </section>

      <Section
        id="screenshots"
        eyebrow="Screenshots"
        title="The real app, in light and dark"
        lead="Every image on this site is a screenshot of the app itself, using the built-in sample datasets."
        tone="raised"
      >
        <Showcase />
      </Section>

      <Section
        id="features"
        eyebrow="Features"
        title="Everything you need to understand a schedule"
        lead="Not just the final numbers: see why each process ran when it did, and what it cost."
        actions={
          <Link to="/features" className="btn">
            See all features <ArrowRight size={18} aria-hidden="true" />
          </Link>
        }
      >
        <ul className={styles.featureGrid}>
          {featureLinks.map((item) => (
            <li key={item.id}>
              <FeatureCard
                icon={item.icon}
                title={item.title}
                text={item.text}
                to={`/features#${item.id}`}
                linkLabel="Learn more"
              />
            </li>
          ))}
        </ul>
      </Section>

      <Section
        id="how-it-works"
        eyebrow="How it works"
        title="Three steps from processes to insight"
        tone="subtle"
      >
        <ol className={styles.steps}>
          {steps.map((step, index) => (
            <li key={step.title} className={styles.step}>
              <div className={styles.stepShot}>
                <Screenshot
                  name={step.shot}
                  sizes="(min-width: 1024px) 360px, 100vw"
                  alt={screenshots[step.shot]}
                />
              </div>
              <div className={styles.stepBody}>
                <span className={styles.stepNumber} aria-hidden="true">
                  {index + 1}
                </span>
                <div>
                  <h3 className={styles.stepTitle}>
                    <span className="visually-hidden">Step {index + 1}: </span>
                    {step.title}
                  </h3>
                  <p className={styles.stepText}>{step.text}</p>
                </div>
              </div>
            </li>
          ))}
        </ol>
      </Section>

      <Section
        id="trust"
        eyebrow="Quality and privacy"
        title="Built to be correct, and to stay out of your business"
        tone="raised"
      >
        <ul className={styles.trustGrid}>
          {trust.map((item) => {
            return (
              <li key={item.title} className={styles.trustItem}>
                <AppIcon
                  name={item.icon}
                  size={22}
                  className={styles.trustIcon}
                  aria-hidden="true"
                />
                <div>
                  <h3 className={styles.trustTitle}>{item.title}</h3>
                  <p className={styles.trustText}>{item.text}</p>
                </div>
              </li>
            );
          })}
        </ul>
        <p className={styles.trustLinks}>
          <Link to="/security">How the app is secured</Link>
          <span aria-hidden="true">·</span>
          <Link to="/privacy">Privacy</Link>
        </p>
      </Section>

      <section className={styles.noticeSection} aria-label="About this simulator">
        <div className="container">
          <Notice />
        </div>
      </section>

      <Section
        id="get-it"
        title="Ready to try it?"
        lead={`Version ${latest.version} for Windows 10 and 11. Free, no administrator rights, no account required.`}
        tone="band"
        align="center"
      >
        <DownloadButton align="center" tone="onBand" />
        <p className={styles.ctaLinks}>
          <Link to="/download#install">Installation steps</Link>
          <span aria-hidden="true">·</span>
          <Link to="/download#verify">Verify the download</Link>
          <span aria-hidden="true">·</span>
          <Link to="/download#source">Run from source</Link>
        </p>
      </Section>
    </>
  );
}
