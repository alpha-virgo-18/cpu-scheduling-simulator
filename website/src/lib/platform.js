/**
 * Detects the visitor's operating system from the browser, for the download button only.
 * Nothing is stored or sent anywhere. The user-agent string decides; navigator.platform and the
 * User-Agent Client Hints platform are only fallbacks when the string says nothing useful.
 * @returns {'windows' | 'mac' | 'linux' | 'android' | 'ios' | 'unknown'}
 */
export function detectPlatform(nav = typeof navigator === 'undefined' ? undefined : navigator) {
  if (!nav) return 'unknown';
  return (
    classify(nav.userAgent ?? '') ??
    classify(nav.platform ?? '') ??
    classify(nav.userAgentData?.platform ?? '') ??
    'unknown'
  );
}

function classify(text) {
  const ua = text.toLowerCase();
  if (/android/.test(ua)) return 'android';
  if (/iphone|ipad|ipod/.test(ua)) return 'ios';
  if (/windows|win32|win64/.test(ua)) return 'windows';
  if (/mac/.test(ua)) return 'mac';
  if (/linux|x11|cros/.test(ua)) return 'linux';
  return null;
}

export const platformNames = {
  mac: 'macOS',
  linux: 'Linux',
  android: 'Android',
  ios: 'iOS',
  unknown: 'your system',
};
