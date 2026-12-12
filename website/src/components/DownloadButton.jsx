import { Download, MonitorSmartphone } from 'lucide-react';
import { useState } from 'react';
import { downloadUrl, formatSize, latest } from '../data/site.js';
import { useDownload } from '../lib/download.jsx';
import { detectPlatform, platformNames } from '../lib/platform.js';
import styles from './DownloadButton.module.css';

/**
 * One-click download of the installer from the GitHub release.
 * Windows visitors get the primary button; others are told the app is for Windows and
 * still get the link.
 */
export default function DownloadButton({
  size = 'lg',
  showMeta = true,
  align = 'left',
  tone = 'default',
  platform: platformOverride,
  label = 'Download for Windows',
}) {
  const [platform] = useState(() => platformOverride ?? detectPlatform());
  const { markStarted } = useDownload();
  const onWindows = platform === 'windows';
  const meta = `Version ${latest.version} · ${formatSize(latest.sizeBytes)} · Windows 10/11, 64-bit`;

  return (
    <div
      className={`${styles.wrap} ${align === 'center' ? styles.center : ''} ${styles[tone] ?? ''}`}
    >
      {!onWindows && (
        <p className={styles.note} data-testid="platform-note">
          <MonitorSmartphone size={18} aria-hidden="true" />
          <span>
            Available for Windows 10/11 (64-bit).
            {platform !== 'unknown' && ` It does not run on ${platformNames[platform]}, `}
            {platform !== 'unknown' ? 'but you can download it here for a Windows PC.' : ''}
          </span>
        </p>
      )}
      <a
        href={downloadUrl()}
        className={`btn ${onWindows ? 'btn-primary' : styles.secondary} ${size === 'lg' ? 'btn-lg' : ''} ${styles.button}`}
        onClick={markStarted}
        data-testid="download-button"
        data-platform={platform}
      >
        <Download size={size === 'lg' ? 22 : 18} aria-hidden="true" />
        <span>{label}</span>
      </a>
      {showMeta && <p className={styles.meta}>{meta}</p>}
    </div>
  );
}
