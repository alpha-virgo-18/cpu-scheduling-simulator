import { Download, Home } from 'lucide-react';
import { Link } from 'react-router-dom';
import { LogoMark } from '../components/Brand.jsx';
import Seo from '../components/Seo.jsx';
import styles from './NotFound.module.css';

export default function NotFound() {
  return (
    <>
      <Seo
        title="Page not found — CPU Scheduling Simulator"
        description="This page does not exist."
        noindex
      />
      <section className={styles.wrap} aria-labelledby="not-found-title">
        <div className="container">
          <LogoMark size={72} className={styles.logo} />
          <p className={styles.code}>404</p>
          <h1 id="not-found-title" className={styles.title}>
            This page does not exist
          </h1>
          <p className="lead">The link may be old, or the address may have a typo.</p>
          <div className={styles.actions}>
            <Link to="/" className="btn btn-primary btn-lg">
              <Home size={20} aria-hidden="true" /> Go to the home page
            </Link>
            <Link to="/download" className="btn btn-lg">
              <Download size={20} aria-hidden="true" /> Download the app
            </Link>
          </div>
        </div>
      </section>
    </>
  );
}
