import Accordion from '../components/Accordion.jsx';
import PageHeader from '../components/PageHeader.jsx';
import Section from '../components/Section.jsx';
import Seo from '../components/Seo.jsx';
import { faq, repo } from '../data/site.js';
import page from './Page.module.css';

export default function Faq() {
  return (
    <>
      <Seo />
      <PageHeader
        eyebrow="FAQ"
        title="Frequently asked questions"
        lead="Short answers about safety, privacy, installation and platforms."
      />
      <Section id="questions" narrow>
        <h2 className="visually-hidden" id="questions-title">
          Questions
        </h2>
        <Accordion items={faq} headingLevel={3} />
        <div className={page.callout}>
          <h2>Still have a question?</h2>
          <p>
            Open an issue on{' '}
            <a href={repo.issues} target="_blank" rel="noopener noreferrer">
              GitHub Issues
              <span className="visually-hidden"> (opens in a new tab)</span>
            </a>
            . Please do not include passwords or other personal data.
          </p>
        </div>
      </Section>
    </>
  );
}
