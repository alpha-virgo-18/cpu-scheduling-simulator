import { describe, expect, it } from 'vitest';
import {
  checksumUrl,
  downloadUrl,
  formatDate,
  formatSize,
  latest,
  releases,
  repo,
  softwareJsonLd,
} from '../src/data/site.js';

describe('site.js release data', () => {
  it('builds the download URL of the GitHub release asset from site.js', () => {
    expect(downloadUrl()).toBe(
      'https://github.com/alpha-virgo-18/cpu-scheduling-simulator/releases/download/v1.0.0/CPU_Scheduling_Simulator_Setup_1.0.0.exe',
    );
    expect(downloadUrl()).toBe(
      `${repo.url}/releases/download/v${latest.version}/${latest.fileName}`,
    );
    expect(checksumUrl()).toBe(`${downloadUrl()}.sha256`);
  });

  it('uses the newest release and the real installer facts', () => {
    expect(latest).toBe(releases[0]);
    expect(latest.version).toBe('1.0.0');
    expect(latest.sizeBytes).toBe(65189812);
    expect(latest.sha256).toMatch(/^[0-9A-F]{64}$/);
  });

  it('formats size and date', () => {
    expect(formatSize(65189812)).toBe('65.2 MB');
    expect(formatDate('2026-12-12')).toBe('12 December 2026');
  });

  it('describes the app as free educational software for Windows', () => {
    const ld = softwareJsonLd();
    expect(ld['@type']).toBe('SoftwareApplication');
    expect(ld.operatingSystem).toBe('Windows 10, Windows 11');
    expect(ld.applicationCategory).toBe('EducationalApplication');
    expect(ld.offers.price).toBe('0');
    expect(ld.license).toContain('MIT');
  });
});
