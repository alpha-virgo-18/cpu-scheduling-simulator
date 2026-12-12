import { ShieldCheck } from 'lucide-react';
import { checksumUrl, latest } from '../data/site.js';
import CopyButton from './CopyButton.jsx';
import styles from './ChecksumBox.module.css';

export default function ChecksumBox({ release = latest }) {
  const command = `Get-FileHash .\\${release.fileName} -Algorithm SHA256`;
  return (
    <div className={styles.box}>
      <div className={styles.row}>
        <div className={styles.labelCol}>
          <span className={styles.label}>
            <ShieldCheck size={18} aria-hidden="true" /> SHA-256
          </span>
          <span className={styles.file}>{release.fileName}</span>
        </div>
      </div>
      <div className={styles.hashRow}>
        <code className={styles.hash} data-testid="sha256">
          {release.sha256}
        </code>
        <CopyButton text={release.sha256} what="SHA-256 checksum" />
      </div>

      <h3 className={styles.subTitle}>Check it in PowerShell</h3>
      <ol className={styles.steps}>
        <li>
          Open <strong>PowerShell</strong> in your Downloads folder (in File Explorer: right-click
          an empty area → <strong>Open in Terminal</strong>).
        </li>
        <li>
          Run this command:
          <div className={styles.hashRow}>
            <code className={styles.command}>{command}</code>
            <CopyButton text={command} what="PowerShell command" />
          </div>
        </li>
        <li>
          Compare the <strong>Hash</strong> it prints with the value above. They must be identical;
          if they differ, the file was changed or damaged — delete it and do not run it.
        </li>
      </ol>
      <p className={styles.alt}>
        The same value is published next to the installer on GitHub:{' '}
        <a href={checksumUrl(release)}>{release.fileName}.sha256</a>
      </p>
    </div>
  );
}
