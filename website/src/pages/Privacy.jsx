import PageHeader, { OnThisPage } from '../components/PageHeader.jsx';
import Section from '../components/Section.jsx';
import Seo from '../components/Seo.jsx';
import { developer, formatDate, paths, product, repo } from '../data/site.js';
import page from './Page.module.css';

const EFFECTIVE = '2026-12-12';

export default function Privacy() {
  return (
    <>
      <Seo />
      <PageHeader
        eyebrow="Privacy"
        title="Privacy policy"
        lead={`${product.name} keeps your data on your PC. It has no servers, no telemetry and no advertising — and this website has no cookies or analytics.`}
      >
        <OnThisPage
          items={[
            { id: 'app', label: 'The desktop app' },
            { id: 'google', label: 'Google sign-in' },
            { id: 'website', label: 'This website' },
            { id: 'rights', label: 'Your choices' },
            { id: 'contact', label: 'Contact' },
          ]}
        />
        <p className={page.updated}>
          Effective <time dateTime={EFFECTIVE}>{formatDate(EFFECTIVE)}</time>. This policy covers
          the {product.name} desktop app and this website, both provided by {developer.name}.
        </p>
      </PageHeader>

      <Section id="privacy-text">
        <div className={page.legal}>
          <h2 id="app">The desktop app</h2>
          <p>
            Everything you create in the app stays on your computer. The installed app stores its
            data in <code>{paths.data}</code>:
          </p>
          <ul>
            <li>
              <strong>Accounts</strong> — your display name, e-mail address and a salted scrypt hash
              of your password (never the password itself), plus a hash of your recovery code.
            </li>
            <li>
              <strong>Simulation history</strong> — the processes, settings and results of the runs
              you save, private to your account.
            </li>
            <li>
              <strong>Settings</strong> — preferences such as the theme and default chart options.
            </li>
            <li>
              <strong>“Remember me”</strong> — if you tick it, a random sign-in token encrypted with
              Windows DPAPI for your Windows account; the database keeps only its SHA-256 digest. It
              is deleted when you sign out.
            </li>
            <li>
              <strong>A log file</strong> (<code>app.log</code>) with technical messages for
              troubleshooting. It contains no passwords, recovery codes or tokens.
            </li>
          </ul>
          <p>
            The app has <strong>no servers</strong> and sends <strong>no telemetry</strong>,
            analytics or crash reports. Nothing is sent to the developer. The Dashboard shows live
            CPU and memory readings of your computer; they are only displayed, never stored or sent.
          </p>

          <h2 id="google">Google sign-in</h2>
          <p>
            “Continue with Google” is optional. If you use it, the app opens Google’s sign-in page
            in your web browser (OAuth 2.0 for desktop apps with PKCE). The app never sees your
            Google password.
          </p>
          <ul>
            <li>
              <strong>What the app receives:</strong> the basic profile scopes{' '}
              <code>openid email profile</code> — your Google account ID, e-mail address, name and
              profile-picture URL.
            </li>
            <li>
              <strong>How it is used:</strong> only to create or sign in to your local account in
              the app and to show your name. Nothing else is requested — no access to Gmail, Drive,
              contacts or any other Google data.
            </li>
            <li>
              <strong>Where it is kept:</strong> only in the app’s database on your computer. It is
              not sent to the developer or to anyone else, not sold and not used for advertising.
            </li>
            <li>
              <strong>Deleting it:</strong> uninstall the app and delete the folder{' '}
              <code>{paths.data}</code>. You can also remove the app’s access at any time in your
              Google Account’s security settings, under your connections to third-party apps.
            </li>
          </ul>
          <p>
            The app’s use of information received from Google APIs adheres to the Google API
            Services User Data Policy, including the Limited Use requirements.
          </p>

          <h2 id="website">This website</h2>
          <ul>
            <li>
              <strong>No cookies, no analytics, no tracking.</strong> The site loads no third-party
              scripts, fonts or images; everything is served from this site.
            </li>
            <li>
              <strong>Theme preference.</strong> If you switch between light and dark, your choice
              is saved in your browser’s local storage on your device. It is never sent anywhere.
            </li>
            <li>
              <strong>Hosting.</strong> The site is hosted on Vercel. Like any web host, Vercel
              processes technical data such as your IP address to deliver the pages.
            </li>
            <li>
              <strong>Downloads.</strong> The installer is served by GitHub (from the project’s
              release page); GitHub’s privacy statement applies to that request.
            </li>
          </ul>

          <h2 id="rights">Your choices</h2>
          <ul>
            <li>Use guest mode: you get every feature and nothing is saved.</li>
            <li>Delete your saved runs with Clear My History in the app.</li>
            <li>
              Remove all app data by uninstalling and deleting <code>{paths.data}</code>.
            </li>
          </ul>

          <h2 id="contact">Contact</h2>
          <p>
            Questions about this policy? Open an issue at{' '}
            <a href={repo.issues}>
              github.com/{repo.owner}/{repo.name}/issues
            </a>
            . Please do not post passwords or other personal data there. If this policy changes, the
            new version is published on this page with a new effective date.
          </p>
        </div>
      </Section>
    </>
  );
}
