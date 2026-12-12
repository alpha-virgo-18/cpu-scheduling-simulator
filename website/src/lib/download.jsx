import { createContext, useCallback, useContext, useMemo, useState } from 'react';

const DownloadContext = createContext({ started: false, markStarted: () => {}, dismiss: () => {} });

/** Remembers (for this visit only) that a download was started, to show the next steps. */
export function DownloadProvider({ children }) {
  const [started, setStarted] = useState(false);
  const markStarted = useCallback(() => setStarted(true), []);
  const dismiss = useCallback(() => setStarted(false), []);
  const value = useMemo(() => ({ started, markStarted, dismiss }), [started, markStarted, dismiss]);
  return <DownloadContext.Provider value={value}>{children}</DownloadContext.Provider>;
}

// eslint-disable-next-line react-refresh/only-export-components
export function useDownload() {
  return useContext(DownloadContext);
}
