import github from '../assets/logos/github-original.svg';
import linkedin from '../assets/logos/linkedin-original.svg';
import matplotlib from '../assets/logos/matplotlib-original.svg';
import pytest from '../assets/logos/pytest-original.svg';
import python from '../assets/logos/python-original.svg';
import qt from '../assets/logos/qt-original.svg';
import react from '../assets/logos/react-original.svg';
import sqlite from '../assets/logos/sqlite-original.svg';
import vite from '../assets/logos/vite.svg';
import windows from '../assets/logos/windows11-original.svg';
import styles from './TechLogo.module.css';

// Official brand marks (via the MIT-licensed devicon set). Trademarks belong to their owners.
const LOGOS = { github, linkedin, matplotlib, pytest, python, qt, react, sqlite, vite, windows };
const MONOCHROME = new Set(['github']);

export default function TechLogo({ name, size = 28, label = '', className = '' }) {
  const src = LOGOS[name];
  if (!src) return null;
  return (
    <img
      src={src}
      width={size}
      height={size}
      alt={label}
      aria-hidden={label ? undefined : true}
      className={`${styles.logo} ${MONOCHROME.has(name) ? styles.mono : ''} ${className}`}
      decoding="async"
      loading="lazy"
    />
  );
}
