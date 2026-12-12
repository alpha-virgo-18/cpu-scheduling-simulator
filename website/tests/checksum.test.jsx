import { act, fireEvent, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import ChecksumBox from '../src/components/ChecksumBox.jsx';
import { latest } from '../src/data/site.js';
import { renderWithProviders } from './render.jsx';

describe('ChecksumBox', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('shows the published SHA-256 and the PowerShell command', () => {
    renderWithProviders(<ChecksumBox />);
    expect(screen.getByTestId('sha256')).toHaveTextContent(latest.sha256);
    expect(
      screen.getByText(`Get-FileHash .\\${latest.fileName} -Algorithm SHA256`),
    ).toBeInTheDocument();
  });

  it('copies the checksum to the clipboard and confirms it', async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, 'clipboard', { value: { writeText }, configurable: true });
    renderWithProviders(<ChecksumBox />);

    const button = screen.getByRole('button', { name: 'Copy: SHA-256 checksum' });
    await act(async () => {
      fireEvent.click(button);
    });

    expect(writeText).toHaveBeenCalledWith(latest.sha256);
    expect(button).toHaveTextContent('Copied');
    expect(screen.getByText('SHA-256 checksum copied to the clipboard')).toBeInTheDocument();
  });

  it('copies the PowerShell command', async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, 'clipboard', { value: { writeText }, configurable: true });
    renderWithProviders(<ChecksumBox />);
    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: 'Copy: PowerShell command' }));
    });
    expect(writeText).toHaveBeenCalledWith(`Get-FileHash .\\${latest.fileName} -Algorithm SHA256`);
  });

  it('says so when copying fails', async () => {
    const writeText = vi.fn().mockRejectedValue(new Error('denied'));
    Object.defineProperty(navigator, 'clipboard', { value: { writeText }, configurable: true });
    renderWithProviders(<ChecksumBox />);
    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: 'Copy: SHA-256 checksum' }));
    });
    expect(screen.getByText(/Could not copy/)).toBeInTheDocument();
  });
});
