import { fireEvent, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import DownloadButton from '../src/components/DownloadButton.jsx';
import DownloadStarted from '../src/components/DownloadStarted.jsx';
import { downloadUrl } from '../src/data/site.js';
import { detectPlatform } from '../src/lib/platform.js';
import { renderWithProviders } from './render.jsx';

describe('detectPlatform', () => {
  const ua = (userAgent, extra = {}) => ({ userAgent, ...extra });

  it('recognises Windows', () => {
    expect(
      detectPlatform(ua('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/140')),
    ).toBe('windows');
    expect(detectPlatform(ua('', { userAgentData: { platform: 'Windows' } }))).toBe('windows');
  });

  it('recognises other systems', () => {
    expect(detectPlatform(ua('Mozilla/5.0 (Macintosh; Intel Mac OS X 14_5) Safari/605'))).toBe(
      'mac',
    );
    expect(detectPlatform(ua('Mozilla/5.0 (X11; Linux x86_64) Firefox/140'))).toBe('linux');
    expect(detectPlatform(ua('Mozilla/5.0 (Linux; Android 15; Pixel 9) Chrome/140'))).toBe(
      'android',
    );
    expect(detectPlatform(ua('Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)'))).toBe(
      'ios',
    );
    expect(detectPlatform(null)).toBe('unknown');
  });
});

describe('DownloadButton', () => {
  it('gives Windows visitors the primary button pointing at the release asset', () => {
    renderWithProviders(<DownloadButton platform="windows" />);
    const link = screen.getByRole('link', { name: /download for windows/i });
    expect(link).toHaveAttribute('href', downloadUrl());
    expect(link).toHaveClass('btn-primary');
    expect(screen.queryByTestId('platform-note')).not.toBeInTheDocument();
    expect(screen.getByText(/Version 1\.0\.0 · 65\.2 MB · Windows 10\/11, 64-bit/)).toBeVisible();
  });

  it('tells other visitors it is for Windows 10/11 and still offers the link', () => {
    renderWithProviders(<DownloadButton platform="mac" />);
    expect(screen.getByTestId('platform-note')).toHaveTextContent(
      'Available for Windows 10/11 (64-bit). It does not run on macOS',
    );
    const link = screen.getByRole('link', { name: /download for windows/i });
    expect(link).toHaveAttribute('href', downloadUrl());
    expect(link).not.toHaveClass('btn-primary');
  });

  it('shows the "download has started" panel after a click, with a retry link', () => {
    renderWithProviders(
      <>
        <DownloadButton platform="windows" />
        <DownloadStarted variant="inline" />
      </>,
    );
    expect(screen.queryByTestId('download-started')).not.toBeInTheDocument();
    const link = screen.getByRole('link', { name: /download for windows/i });
    link.addEventListener('click', (event) => event.preventDefault()); // no navigation in jsdom
    fireEvent.click(link);
    const panel = screen.getByTestId('download-started');
    expect(panel).toHaveTextContent('Your download has started');
    expect(panel).toHaveTextContent('More info → Run anyway');
    expect(screen.getByRole('link', { name: /click here to download it again/i })).toHaveAttribute(
      'href',
      downloadUrl(),
    );
    fireEvent.click(screen.getByRole('button', { name: 'Close' }));
    expect(screen.queryByTestId('download-started')).not.toBeInTheDocument();
  });
});
