import { Check, Copy } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import styles from './CopyButton.module.css';

async function copyText(text) {
  if (navigator.clipboard?.writeText) {
    await navigator.clipboard.writeText(text);
    return;
  }
  // Fallback for browsers without the async clipboard API.
  const area = document.createElement('textarea');
  area.value = text;
  area.setAttribute('readonly', '');
  area.style.position = 'fixed';
  area.style.opacity = '0';
  document.body.appendChild(area);
  area.select();
  const ok = document.execCommand?.('copy');
  area.remove();
  if (!ok) throw new Error('copy failed');
}

export default function CopyButton({
  text,
  label = 'Copy',
  copiedLabel = 'Copied',
  what = 'Text',
}) {
  const [state, setState] = useState('idle');
  const timer = useRef();

  useEffect(() => () => clearTimeout(timer.current), []);

  async function onClick() {
    try {
      await copyText(text);
      setState('copied');
    } catch {
      setState('failed');
    }
    clearTimeout(timer.current);
    timer.current = setTimeout(() => setState('idle'), 2500);
  }

  return (
    <>
      <button
        type="button"
        className={`btn btn-sm ${styles.button} ${state === 'copied' ? styles.copied : ''}`}
        onClick={onClick}
        aria-label={`${label}: ${what}`}
      >
        {state === 'copied' ? (
          <Check size={16} aria-hidden="true" />
        ) : (
          <Copy size={16} aria-hidden="true" />
        )}
        <span>{state === 'copied' ? copiedLabel : label}</span>
      </button>
      <span className="visually-hidden" role="status" aria-live="polite">
        {state === 'copied' && `${what} copied to the clipboard`}
        {state === 'failed' &&
          `Could not copy. Select the ${what.toLowerCase()} and copy it manually.`}
      </span>
    </>
  );
}
