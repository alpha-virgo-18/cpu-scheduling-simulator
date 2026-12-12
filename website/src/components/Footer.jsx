import { Link } from 'react-router-dom';
import { developer, latest, license, manual, product, repo } from '../data/site.js';
import { LogoMark } from './Brand.jsx';
import TechLogo from './TechLogo.jsx';
import styles from './Footer.module.css';

const columns = [
  {
    title: 'Product',
    links: [
      { to: '/features', label: 'Features' },
      { to: '/download', label: 'Download' },
      { to: '/changelog', label: 'Changelog' },
      { to: '/guide', label: 'Guide' },
    ],
  },
  {
    title: 'Resources',
    links: [
      { href: manual.href, label: manual.label },
      { to: '/faq', label: 'FAQ' },
      { to: '/security', label: 'Security' },
      { to: '/privacy', label: 'Privacy' },
      { to: '/license', label: 'License' },
      { href: repo.url, label: 'Source code on GitHub', external: true },
    ],
  },
  {
    title: 'Developer',
    links: [
      { to: '/developer', label: 'About the developer' },
      { href: developer.github, label: 'GitHub', external: true, logo: 'github' },
      { href: developer.linkedin, label: 'LinkedIn', external: true, logo: 'linkedin' },
    ],
  },
];

function FooterLink({ link }) {
  if (link.to) return <Link to={link.to}>{link.label}</Link>;
  return (
    <a
      href={link.href}
      {...(link.external ? { target: '_blank', rel: 'noopener noreferrer' } : {})}
      className={link.logo ? styles.withLogo : undefined}
    >
      {link.logo && <TechLogo name={link.logo} size={16} />}
      {link.label}
      {link.external && <span className="visually-hidden"> (opens in a new tab)</span>}
    </a>
  );
}

export default function Footer() {
  return (
    <footer className={styles.footer}>
      <div className={`container ${styles.grid}`}>
        <div className={styles.about}>
          <div className={styles.brand}>
            <LogoMark size={40} />
            <span className={styles.name}>{product.name}</span>
          </div>
          <p className={styles.blurb}>
            Free, open-source desktop app for learning CPU scheduling on Windows 10 and 11. Version{' '}
            {latest.version}.
          </p>
          <p className={styles.honesty} data-testid="footer-honesty">
            {product.honesty}
          </p>
        </div>
        {columns.map((column) => (
          <nav key={column.title} aria-label={column.title} className={styles.column}>
            <h2 className={styles.heading}>{column.title}</h2>
            <ul>
              {column.links.map((link) => (
                <li key={link.label}>
                  <FooterLink link={link} />
                </li>
              ))}
            </ul>
          </nav>
        ))}
      </div>
      <div className="container">
        <div className={styles.bottom}>
          <p>
            © {license.year} {license.holder} · <Link to="/license">{license.name}</Link>
          </p>
          <p>
            Built by <Link to="/developer">{developer.name}</Link>, {developer.degree},{' '}
            {developer.university}.
          </p>
        </div>
      </div>
    </footer>
  );
}
