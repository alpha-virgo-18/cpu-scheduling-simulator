import { BookOpen, Download as DownloadIcon } from 'lucide-react';
import PageHeader, { OnThisPage } from '../components/PageHeader.jsx';
import ScreenshotGallery from '../components/ScreenshotGallery.jsx';
import Section from '../components/Section.jsx';
import Seo from '../components/Seo.jsx';
import { appPages, keyboardTips, manual, quickStart } from '../data/site.js';
import page from './Page.module.css';

const gallery = [
  { name: 'signin', caption: 'Sign-in screen' },
  { name: 'dashboard', caption: 'Dashboard' },
  { name: 'processes', caption: 'Process Manager' },
  { name: 'algorithms', caption: 'Scheduling Algorithms' },
  { name: 'simulation', caption: 'Simulation: Gantt chart and playback' },
  { name: 'mlfq', caption: 'MLFQ playback, one queue per level' },
  { name: 'analysis', caption: 'Performance Analysis' },
  { name: 'fairness', caption: 'Fairness and starvation' },
  { name: 'aging', caption: 'Aging: with and without' },
  { name: 'sweep', caption: 'Round Robin quantum sweep' },
  { name: 'battle', caption: 'Algorithm Battle' },
  { name: 'history', caption: 'Simulation History comparison' },
  { name: 'tour', caption: 'Guided tour (step 4 of 13)' },
];

export default function Guide() {
  return (
    <>
      <Seo />
      <PageHeader
        eyebrow="Guide"
        title="Getting started"
        lead="New here? Accept the guided tour when the app offers it — or follow the steps below. The illustrated user manual covers everything in detail."
      >
        <OnThisPage
          items={[
            { id: 'quick-start', label: 'Quick start' },
            { id: 'pages', label: 'What each page does' },
            { id: 'screens', label: 'Screenshots' },
            { id: 'manual', label: 'User manual' },
            { id: 'keyboard', label: 'Keyboard and mouse' },
          ]}
        />
      </PageHeader>

      <Section id="quick-start" eyebrow="Quick start" title="Your first simulation in seven steps">
        <ol className={page.numbered}>
          {quickStart.map((step) => (
            <li key={step}>{step}</li>
          ))}
        </ol>
        <p className={page.note}>
          CSV import accepts the columns <code>pid, arrival_time, burst_time</code> and optionally{' '}
          <code>name, priority</code>; common aliases such as <code>AT</code> and <code>BT</code>{' '}
          are recognised, and every invalid row is reported with its row number.
        </p>
      </Section>

      <Section
        id="pages"
        eyebrow="The app"
        title="What each page does"
        lead="The sidebar groups the pages into Workspace, Analysis and Application."
        tone="raised"
      >
        <ul className={`${page.grid2} ${page.grid3} ${page.plainList}`}>
          {appPages.map((item) => (
            <li key={item.name} className={page.tile}>
              <h3 className={page.tileTitle}>{item.name}</h3>
              <p className={page.tileText}>{item.text}</p>
            </li>
          ))}
        </ul>
      </Section>

      <Section
        id="screens"
        eyebrow="Screenshots"
        title="A tour of the screens"
        lead="Select a screenshot to enlarge it. Use ← and → to move between them, Esc to close."
      >
        <ScreenshotGallery items={gallery} />
      </Section>

      <Section id="manual" eyebrow="Documentation" title="User manual" tone="subtle">
        <div className={page.manual}>
          <span className={page.manualIcon} aria-hidden="true">
            <BookOpen size={30} />
          </span>
          <div className={page.manualText}>
            <h3>CPU Scheduling Simulator — User Manual</h3>
            <p>
              An illustrated PDF with every page, the algorithms, MLFQ, aging, the quantum sweep,
              accounts and exports. The same manual opens from the app’s sidebar, Settings and
              About.
            </p>
          </div>
          <a className="btn btn-primary" href={manual.href} type="application/pdf">
            <DownloadIcon size={18} aria-hidden="true" /> Open the manual (PDF)
          </a>
        </div>
      </Section>

      <Section
        id="keyboard"
        eyebrow="Tips"
        title="Keyboard and mouse"
        lead="Dialogs in the app open inside the window and work fully with the keyboard."
      >
        <div className="table-wrap">
          <table className="table">
            <caption className="visually-hidden">Keyboard and mouse tips</caption>
            <thead>
              <tr>
                <th scope="col">Keys</th>
                <th scope="col">What it does</th>
              </tr>
            </thead>
            <tbody>
              {keyboardTips.map((tip) => (
                <tr key={tip.text}>
                  <th scope="row">
                    <span className={page.keys}>
                      {tip.keys.map((key, index) => (
                        <span key={key} className={page.keys}>
                          {index > 0 && <span aria-hidden="true">+</span>}
                          <kbd>{key}</kbd>
                        </span>
                      ))}
                    </span>
                  </th>
                  <td>{tip.text}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>
    </>
  );
}
