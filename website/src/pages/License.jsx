import PageHeader from '../components/PageHeader.jsx';
import Section from '../components/Section.jsx';
import Seo from '../components/Seo.jsx';
import { MIT_TEXT } from '../data/license.js';
import { repo } from '../data/site.js';
import page from './Page.module.css';

export default function License() {
  return (
    <>
      <Seo />
      <PageHeader
        eyebrow="License"
        title="MIT License"
        lead="You may use, copy, change and share the app and its source code, including commercially, as long as the copyright and permission notice stay with it."
      />
      <Section id="license-text">
        <h2 id="license-text-title" className="visually-hidden">
          Licence text
        </h2>
        <pre className={page.licenseText}>{MIT_TEXT}</pre>
        <p className={page.updated}>
          The same text is in the <a href={`${repo.url}/blob/main/LICENSE`}>LICENSE</a> file of the
          repository. Third-party libraries used by the app keep their own licences.
        </p>
      </Section>
    </>
  );
}
