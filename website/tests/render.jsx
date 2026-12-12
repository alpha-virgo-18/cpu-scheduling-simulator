import { render } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { DownloadProvider } from '../src/lib/download.jsx';
import { ThemeProvider } from '../src/lib/theme.jsx';

/** Renders a component with the providers the site uses. */
export function renderWithProviders(ui, { route = '/' } = {}) {
  return render(
    <MemoryRouter initialEntries={[route]}>
      <ThemeProvider>
        <DownloadProvider>{ui}</DownloadProvider>
      </ThemeProvider>
    </MemoryRouter>,
  );
}
