import { fireEvent, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import Faq from '../src/pages/Faq.jsx';
import { faq } from '../src/data/site.js';
import { renderWithProviders } from './render.jsx';

describe('FAQ accordion', () => {
  it('lists every question collapsed', () => {
    renderWithProviders(<Faq />, { route: '/faq' });
    const buttons = screen.getAllByRole('button', { expanded: false });
    expect(buttons).toHaveLength(faq.length);
    expect(
      screen.getByRole('button', { name: 'Does it change the Windows scheduler?' }),
    ).toBeInTheDocument();
  });

  it('toggles a panel from its header button (a native button: Enter and Space work)', () => {
    renderWithProviders(<Faq />, { route: '/faq' });
    const first = screen.getByRole('button', { name: faq[0].q });
    expect(first.tagName).toBe('BUTTON');
    expect(first).toHaveAttribute('type', 'button');
    const panel = document.getElementById(first.getAttribute('aria-controls'));
    expect(panel).toHaveAttribute('role', 'region');
    expect(panel).not.toBeVisible();

    first.focus();
    fireEvent.click(first); // what a browser does for Enter / Space on a focused button
    expect(first).toHaveAttribute('aria-expanded', 'true');
    expect(panel).toBeVisible();
    expect(panel).toHaveTextContent(/^No\./);
    expect(first).toHaveFocus();

    fireEvent.click(first);
    expect(first).toHaveAttribute('aria-expanded', 'false');
    expect(panel).not.toBeVisible();
  });

  it('moves focus with the arrow keys, Home and End', () => {
    renderWithProviders(<Faq />, { route: '/faq' });
    const buttons = faq.map((item) => screen.getByRole('button', { name: item.q }));
    buttons[0].focus();
    fireEvent.keyDown(buttons[0], { key: 'ArrowDown' });
    expect(buttons[1]).toHaveFocus();
    fireEvent.keyDown(buttons[1], { key: 'ArrowUp' });
    expect(buttons[0]).toHaveFocus();
    fireEvent.keyDown(buttons[0], { key: 'ArrowUp' });
    expect(buttons[buttons.length - 1]).toHaveFocus();
    fireEvent.keyDown(buttons[buttons.length - 1], { key: 'Home' });
    expect(buttons[0]).toHaveFocus();
    fireEvent.keyDown(buttons[0], { key: 'End' });
    expect(buttons[buttons.length - 1]).toHaveFocus();
  });
});
