// Sets the theme before the page is drawn: the visitor's saved choice, else the system setting.
(function () {
  var theme = 'light';
  try {
    var saved = localStorage.getItem('theme');
    if (saved === 'light' || saved === 'dark') theme = saved;
    else if (window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches)
      theme = 'dark';
  } catch {
    /* storage blocked: keep the default */
  }
  document.documentElement.setAttribute('data-theme', theme);
})();
