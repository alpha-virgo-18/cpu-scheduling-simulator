// Single source of truth for the website. Every fact here comes from the project files:
// README.md, docs/User_Manual.pdf, docs/QA_REPORT.md, PROJECT_PROGRESS.md,
// packaging/build.py, packaging/installer.iss and the installer's .sha256 file.
// To publish a new version: add it at the top of `releases`, then update `changelog`.

export const product = {
  name: 'CPU Scheduling Simulator',
  shortName: 'CPU Scheduler',
  tagline: 'See CPU scheduling happen, one time unit at a time.',
  description:
    'A free, open-source Windows desktop app for learning CPU scheduling. Run seven algorithms on the same workload, watch the schedule on an interactive Gantt chart and compare waiting, turnaround, response time and fairness.',
  honesty:
    'CPU Scheduling Simulator is an educational simulation. It models one simulated CPU and does not read, control or change the Windows scheduler or any real process.',
};

export const repo = {
  owner: 'alpha-virgo-18',
  name: 'cpu-scheduling-simulator',
  get url() {
    return `https://github.com/${this.owner}/${this.name}`;
  },
  get issues() {
    return `${this.url}/issues`;
  },
  get releases() {
    return `${this.url}/releases`;
  },
  get cloneUrl() {
    return `${this.url}.git`;
  },
};

// Newest first.
export const releases = [
  {
    version: '1.0.0',
    date: '2026-12-12',
    fileName: 'CPU_Scheduling_Simulator_Setup_1.0.0.exe',
    sizeBytes: 65189812,
    sha256: '6CF593999A046D554526957B460E62A52CB3BC6BEA0BC3D3981A5CC43BF3FAAC',
  },
];

export const latest = releases[0];

export function downloadUrl(release = latest) {
  return `${repo.url}/releases/download/v${release.version}/${release.fileName}`;
}

export function checksumUrl(release = latest) {
  return `${downloadUrl(release)}.sha256`;
}

export function releasePageUrl(release = latest) {
  return `${repo.url}/releases/tag/v${release.version}`;
}

/** 65189812 -> "65.2 MB" (decimal megabytes, as Windows' download bar shows them). */
export function formatSize(bytes) {
  return `${(bytes / 1_000_000).toFixed(1)} MB`;
}

/** "2026-12-12" -> "12 December 2026" (fixed locale, so tests and output never change). */
export function formatDate(iso) {
  const [y, m, d] = iso.split('-').map(Number);
  const months = [
    'January',
    'February',
    'March',
    'April',
    'May',
    'June',
    'July',
    'August',
    'September',
    'October',
    'November',
    'December',
  ];
  return `${d} ${months[m - 1]} ${y}`;
}

export const site = {
  // Live site URL (the build also writes it into index.html; keep public/sitemap.xml and robots.txt in step).
  url: 'https://cpu-scheduling-simulator-plum.vercel.app',
  locale: 'en',
};

export const developer = {
  name: 'Huzaifa Ali',
  initials: 'HA',
  degree: 'BS Software Engineering',
  university: 'Air University, Islamabad',
  github: 'https://github.com/alpha-virgo-18',
  linkedin: 'https://www.linkedin.com/in/huzaifaali1/',
};

export const license = {
  name: 'MIT',
  year: 2026,
  holder: 'Huzaifa Ali',
};

export const requirements = [
  { label: 'Operating system', value: 'Windows 10 or Windows 11, 64-bit (x64)' },
  { label: 'Download size', value: `${formatSize(latest.sizeBytes)} installer` },
  { label: 'Disk space', value: 'About 210 MB once installed' },
  { label: 'Permissions', value: 'No administrator rights — installs for the current user' },
  { label: 'Screen', value: 'Window works down to 960 × 560; 1366 × 768 or larger recommended' },
  {
    label: 'Internet',
    value: 'Not needed, except for the optional “Continue with Google” sign-in',
  },
  { label: 'Python', value: 'Not needed — everything is included in the installer' },
];

export const paths = {
  program: '%LOCALAPPDATA%\\Programs\\CPU Scheduling Simulator',
  data: '%LOCALAPPDATA%\\CPU Scheduling Simulator',
};

export const stats = [
  { value: '7', label: 'scheduling algorithms' },
  { value: '414', label: 'automated tests, all passing' },
  { value: '7,500', label: 'random workloads cross-checked against reference schedulers' },
  { value: '113/113', label: 'QA checks across 15 scenarios' },
];

export const highlights = [
  {
    icon: 'Cpu',
    title: '7 algorithms',
    text: 'FCFS, SJF, SRTF, Round Robin, Priority (both variants) and a Multilevel Feedback Queue.',
  },
  {
    icon: 'PlayCircle',
    title: 'Step-by-step playback',
    text: 'Replay any schedule and see the CPU, the ready queue and every state change.',
  },
  {
    icon: 'Scale',
    title: 'Fairness and starvation',
    text: 'Jain’s index, waiting-time spread and ⚠ flags show who waited too long.',
  },
  {
    icon: 'ShieldCheck',
    title: 'Private and free',
    text: 'Your data never leaves your PC. Open source under the MIT licence.',
  },
];

export const algorithms = [
  {
    short: 'FCFS',
    name: 'First Come First Serve',
    preemptive: false,
    selects: 'Earliest arrival',
    ties: 'Equal arrival times: natural process ID order (P2 before P10).',
    strengths: 'Simple, fair in arrival order, no starvation.',
    weaknesses: 'Convoy effect: short jobs wait behind long ones.',
  },
  {
    short: 'SJF',
    name: 'Shortest Job First',
    preemptive: false,
    selects: 'Smallest burst time',
    ties: 'Burst time, then arrival time, then process ID.',
    strengths: 'Minimises average waiting time among non-preemptive policies.',
    weaknesses: 'Needs burst times in advance; long jobs can starve.',
  },
  {
    short: 'SRTF',
    name: 'Shortest Remaining Time First',
    preemptive: true,
    selects: 'Least remaining time',
    ties: 'Remaining time, then arrival, then ID; preempts only if strictly shorter.',
    strengths: 'Lowest average waiting time; very responsive to short jobs.',
    weaknesses: 'Many context switches; long jobs can starve.',
  },
  {
    short: 'RR',
    name: 'Round Robin',
    preemptive: true,
    selects: 'FIFO, at most one quantum each',
    ties: 'Arrivals at a quantum boundary are queued before the preempted process.',
    strengths: 'Fair time sharing and good response time.',
    weaknesses: 'Higher turnaround; performance depends heavily on the quantum.',
  },
  {
    short: 'Priority NP',
    name: 'Priority (Non-preemptive)',
    preemptive: false,
    selects: 'Highest priority',
    ties: 'Priority, then arrival time, then process ID.',
    strengths: 'Honours importance of processes; few context switches.',
    weaknesses: 'Low-priority processes can starve unless aging is turned on.',
  },
  {
    short: 'Priority P',
    name: 'Priority (Preemptive)',
    preemptive: true,
    selects: 'Highest priority',
    ties: 'Priority, then arrival, then ID; preempts only if strictly higher priority.',
    strengths: 'Urgent processes get the CPU immediately.',
    weaknesses: 'Starvation of low-priority work (aging helps); more context switches.',
  },
  {
    short: 'MLFQ',
    name: 'Multilevel Feedback Queue',
    preemptive: true,
    selects: 'Front of the highest non-empty level',
    ties: 'Highest non-empty level first, FIFO inside a level; a process preempted by a higher level returns to the front of its queue.',
    strengths: 'Good response for short jobs with no burst-time knowledge; adapts to behaviour.',
    weaknesses: 'Long jobs can starve without a priority boost; several parameters to tune.',
  },
];

// Screenshot names match public/screenshots/<theme>_<name>-<1x|2x>.<webp|png>.
export const screenshots = {
  dashboard: 'Dashboard with workload statistics, recent runs and quick actions',
  processes: 'Process Manager with an eight-process workload and its results',
  algorithms: 'Scheduling Algorithms page with the seven algorithm cards and parameters',
  simulation:
    'Simulation page: Round Robin Gantt chart with context-switch blocks and playback at t = 9',
  analysis: 'Performance Analysis with metric cards, fairness measures and per-process chart',
  battle: 'Algorithm Battle comparing all seven algorithms, best values marked with a star',
  history: 'Simulation History comparing saved runs side by side',
  mlfq: 'MLFQ playback showing one queue per level, process levels and state transitions',
  aging: 'Aging comparison table and chart: waiting time with and without aging',
  sweep: 'Round Robin quantum sweep with the knee and the 80 % rule marked',
  fairness: 'Fairness and starvation measures for FCFS on the classic textbook workload',
  tour: 'Guided tour highlighting the Gantt chart (step 4 of 13)',
  signin: 'Sign-in screen with local accounts, Continue with Google and guest mode',
};

export const featureGroups = [
  {
    id: 'algorithms',
    title: 'Seven scheduling algorithms',
    shot: 'algorithms',
    lead: 'Every classic policy, each in its own tested module, with its rules explained on the card.',
    bullets: [
      'FCFS, SJF, SRTF, Round Robin, Priority (non-preemptive and preemptive) and a Multilevel Feedback Queue.',
      'Each card shows how the algorithm selects, its tie-breaking rule, strengths and weaknesses.',
      'Configurable time quantum and priority direction (lower or higher number = more urgent).',
      'Deterministic results: ties go to the algorithm key, then arrival time, then natural PID order.',
    ],
  },
  {
    id: 'gantt',
    title: 'Interactive Gantt chart and playback',
    shot: 'simulation',
    lead: 'Watch the schedule unfold instead of working it out on paper.',
    bullets: [
      'Zoom, pan and hover for details; time labels and per-process rows; export as PNG, SVG or PDF.',
      'Play, pause, step by time unit or by event at 0.5×–16× speed, or drag the scrubber.',
      'Live CPU state, ready queue in pick order, process-state table with progress and a log of every transition.',
    ],
  },
  {
    id: 'mlfq',
    title: 'Multilevel Feedback Queue',
    shot: 'mlfq',
    lead: 'See how a process moves between levels as it uses up its quantum.',
    bullets: [
      '2–4 levels with a quantum per level; the last level runs round robin or FCFS.',
      'Optional priority boost every S time units moves waiting processes back to the top level.',
      'Playback shows one queue per level, each process’s level and every demotion and boost.',
    ],
  },
  {
    id: 'performance',
    title: 'Performance analysis with formulas',
    shot: 'analysis',
    lead: 'Every number comes with the formula that produced it.',
    bullets: [
      'Waiting, turnaround and response time per process and on average.',
      'CPU utilisation, throughput, idle time and context switches.',
      'Turnaround split into execution and waiting, CPU time breakdown and generated observations.',
    ],
  },
  {
    id: 'fairness',
    title: 'Fairness, starvation and aging',
    shot: 'aging',
    lead: 'Averages hide the processes that suffer most. These measures do not.',
    bullets: [
      'Longest wait, waiting-time spread, normalized turnaround and Jain’s fairness index.',
      '⚠ flags for processes that waited longer than a threshold you set (or twice the average).',
      'Aging for both priority algorithms, with a with / without aging comparison.',
    ],
  },
  {
    id: 'battle',
    title: 'Algorithm Battle',
    shot: 'battle',
    lead: 'All seven algorithms on one workload, with identical settings.',
    bullets: [
      'Performance and fairness tables with the best value per metric marked ★.',
      'Small-multiple bar charts and one shared starvation threshold for every run.',
      'Notes on the trade-offs instead of a single “winner”.',
    ],
  },
  {
    id: 'quantum',
    title: 'Round Robin quantum sweep',
    shot: 'sweep',
    lead: 'Find a sensible time quantum for your workload.',
    bullets: [
      'Average times and context switches for every quantum, side by side.',
      'The knee of the context-switch curve and the 80 % rule of thumb are marked.',
      'One click applies the suggested quantum.',
    ],
  },
  {
    id: 'overhead',
    title: 'Context-switch overhead',
    shot: 'simulation',
    lead: 'Make the cost of switching visible.',
    bullets: [
      'Optional switch cost inserts cross-hatched blocks in the Gantt chart.',
      'Overhead is never counted as busy time, so utilisation drops as it should.',
      'Compare the same run with and without overhead.',
    ],
  },
  {
    id: 'workloads',
    title: 'Workloads',
    shot: 'processes',
    lead: 'Build the exact scenario you want to study.',
    bullets: [
      'Process manager with inline validation, search and sort.',
      'Six built-in sample datasets, including a starvation demo, and a random generator with preview.',
      'CSV import (with row-by-row error messages) and CSV export.',
    ],
  },
  {
    id: 'history',
    title: 'History and reports',
    shot: 'history',
    lead: 'Keep your runs and take them with you.',
    bullets: [
      'Every run saved to your account’s history; reopen, delete or compare up to 8 runs side by side.',
      'Full PDF report with settings, Gantt chart, metrics, fairness and observations.',
      'CSV exports of processes, results, metrics, timeline and comparisons.',
    ],
  },
  {
    id: 'accounts',
    title: 'Local accounts',
    shot: 'signin',
    lead: 'Your history is yours, even on a shared PC.',
    bullets: [
      'Local accounts with salted scrypt password hashes, lockout after 5 wrong passwords and a recovery code.',
      'Optional “Continue with Google”, or guest mode with full access (nothing is saved).',
      '“Remember me” token encrypted with Windows DPAPI for your Windows account.',
    ],
  },
  {
    id: 'help',
    title: 'Help built in',
    shot: 'tour',
    lead: 'Start without reading a manual — or read one.',
    bullets: [
      'A 13-step guided tour that highlights the real controls, with optional “do it for me” actions.',
      'An illustrated user manual (PDF), opened from inside the app.',
      'Light and dark themes; in-app dialogs that work with the keyboard.',
    ],
  },
];

export const installSteps = [
  {
    title: 'Download the installer',
    text: `Save ${latest.fileName} (${formatSize(latest.sizeBytes)}). You can check its SHA-256 checksum before you run it.`,
  },
  {
    title: 'Run it and allow it',
    text: 'If Windows shows “Windows protected your PC”, select More info, then Run anyway. The installer is not code-signed, so SmartScreen does not know the publisher yet. If asked, choose to install for yourself only — no administrator rights are needed.',
  },
  {
    title: 'Finish and start the app',
    text: 'Follow the setup wizard (a desktop icon is optional) and start CPU Scheduling Simulator from the Start menu. Sign in, create a local account or continue as a guest.',
  },
];

export const uninstallSteps = [
  'Open Settings → Apps → Installed apps (on Windows 10: Settings → Apps → Apps & features).',
  'Find CPU Scheduling Simulator in the list, open its ⋯ menu and choose Uninstall.',
  `Your accounts and history in ${paths.data} are kept. Delete that folder too if you want to remove them.`,
];

export const sourceSteps = [
  { text: 'Install Python 3.12 or newer and Git.' },
  { text: 'Clone the repository:', code: `git clone ${repo.cloneUrl}\ncd ${repo.name}` },
  {
    text: 'Create a virtual environment and install the requirements:',
    code: 'python -m venv venv\nvenv\\Scripts\\python.exe -m pip install -r requirements.txt',
  },
  { text: 'Start the app:', code: 'run.bat' },
  {
    text: 'Run the test suite (optional, about 7–11 minutes):',
    code: 'venv\\Scripts\\python.exe -m pytest',
  },
];

export const appPages = [
  {
    name: 'Dashboard',
    text: 'Workload and latest-run statistics, a trend chart of recent runs, the burst-time distribution, recent history and quick actions. Live host CPU and memory readings are clearly labelled as real, not simulated.',
  },
  {
    name: 'Process Manager',
    text: 'Add, edit, delete, search and sort processes with inline validation; load one of six sample datasets, generate random processes, or import and export CSV.',
  },
  {
    name: 'Scheduling Algorithms',
    text: 'Pick an algorithm and its parameters, configure MLFQ levels and aging, add context-switch overhead and compare with/without it, compare aging, and run the Round Robin quantum sweep.',
  },
  {
    name: 'Simulation',
    text: 'The Gantt chart and playback: running process, ready queue (or one queue per MLFQ level), process states and a log of every transition.',
  },
  {
    name: 'Performance Analysis',
    text: 'Metrics with formulas, fairness and starvation measures, per-process charts and tables, CPU time breakdown and generated observations — for the current run or any saved run.',
  },
  {
    name: 'Algorithm Battle',
    text: 'All seven algorithms on the same processes and settings, with the best value per measure marked ★.',
  },
  {
    name: 'Simulation History',
    text: 'Your saved runs: open, delete, clear, or compare up to 8 runs side by side.',
  },
  {
    name: 'Settings',
    text: 'Account (name, e-mail, password, sign out), theme, auto-save, default Gantt options, help (tour, manual) and data locations.',
  },
  {
    name: 'About',
    text: 'Algorithms, operating-system concepts, conventions, formulas and the technology used.',
  },
];

export const quickStart = [
  'Sign in, create a local account, or continue as a guest.',
  'Process Manager → load a sample dataset, generate random processes, import a CSV, or type processes in. PIDs must be unique, arrival time ≥ 0, burst time > 0.',
  'Scheduling Algorithms → pick an algorithm and its parameters → Run Simulation.',
  'Simulation → inspect the Gantt chart, press Play or step through events.',
  'Performance Analysis → read the metrics and the per-process breakdown.',
  'Algorithm Battle → compare all seven algorithms on the same workload.',
  'Export the run as CSV or PDF, or reopen it later from Simulation History.',
];

export const keyboardTips = [
  { keys: ['Esc'], text: 'Cancel an in-app dialog, or leave the guided tour.' },
  {
    keys: ['Enter'],
    text: 'Press the highlighted button in a dialog (for delete, clear, reset and sign out, that is Cancel).',
  },
  { keys: ['Tab'], text: 'Move between the buttons of a dialog; focus stays inside the dialog.' },
  { keys: ['→', 'Enter'], text: 'Next step of the guided tour.' },
  { keys: ['←'], text: 'Previous step of the guided tour.' },
  {
    keys: ['Ctrl', 'click'],
    text: 'Select several runs in Simulation History (Shift + click selects a range) to compare them.',
  },
  {
    keys: ['Mouse wheel'],
    text: 'Zoom the Gantt chart; drag to pan and hover a block for details.',
  },
];

export const faq = [
  {
    id: 'windows-scheduler',
    q: 'Does it change the Windows scheduler?',
    a: 'No. It is an educational simulation of one CPU. It does not read, control or change the Windows scheduler or any real process. The only real readings are the clearly labelled host CPU and memory figures on the Dashboard.',
  },
  {
    id: 'data-upload',
    q: 'Is any of my data uploaded?',
    a: 'No. Accounts, settings and history are stored only on your PC. The app has no servers and sends no telemetry. The only network connection it makes is to Google, and only when you choose “Continue with Google”.',
  },
  {
    id: 'smartscreen',
    q: 'Why does Windows show “Windows protected your PC”?',
    a: 'The installer is not code-signed, so Microsoft Defender SmartScreen does not recognise the publisher yet. Select More info, then Run anyway. To be sure the file is genuine, compare its SHA-256 checksum with the one on the Download page before you run it.',
  },
  {
    id: 'python',
    q: 'Do I need Python?',
    a: 'No. The installer contains everything the app needs. Python 3.12 or newer is only needed if you want to run the app from its source code.',
  },
  {
    id: 'google-internet',
    q: 'Does Google sign-in need the internet?',
    a: 'Yes, but only for the sign-in itself: “Continue with Google” opens Google’s sign-in page in your web browser. Local accounts and guest mode work completely offline.',
  },
  {
    id: 'data-location',
    q: 'Where is my data?',
    a: `In ${paths.data} — the database with your accounts and history, your settings, the encrypted “Remember me” token and a log file. The program itself is installed in ${paths.program}.`,
  },
  {
    id: 'update-uninstall',
    q: 'How do I update or uninstall it?',
    a: 'To update, download the newer installer and run it; it replaces the program and keeps your data. To uninstall, open Settings → Apps → Installed apps, find CPU Scheduling Simulator and choose Uninstall. Your data folder is kept unless you delete it.',
  },
  {
    id: 'mac-linux',
    q: 'Is there a version for macOS or Linux?',
    a: 'No. The installer is for Windows 10 and 11 (64-bit) only, and the app uses Windows features such as DPAPI encryption.',
  },
  {
    id: 'free',
    q: 'Is it free?',
    a: 'Yes. It is free and open source under the MIT licence. There are no ads, no paid tiers and no account is required.',
  },
];

export const changelog = [
  {
    version: '1.0.0',
    date: '2026-12-12',
    title: 'First public release',
    sections: [
      {
        heading: 'Scheduling',
        items: [
          'Seven algorithms: FCFS, SJF, SRTF, Round Robin, Priority (non-preemptive and preemptive) and Multilevel Feedback Queue (2–4 levels, per-level quantum, FCFS or round-robin bottom level, priority boost).',
          'Aging for both priority algorithms, with a with / without aging comparison.',
          'Optional context-switch overhead, with a with / without overhead comparison.',
          'Round Robin quantum sweep with the knee of the curve and the 80 % rule; one click applies the quantum.',
        ],
      },
      {
        heading: 'Visualisation and analysis',
        items: [
          'Interactive Gantt chart (zoom, pan, hover details, PNG/SVG/PDF export) and step-by-step playback with CPU state, ready/level queues, process-state table and transition log.',
          'Performance metrics with formulas; fairness measures (longest wait, waiting-time spread, normalized turnaround, Jain’s index) and ⚠ starvation flags.',
          'Algorithm Battle: all seven algorithms on one workload, ★ best value per metric.',
        ],
      },
      {
        heading: 'Workloads, history and reports',
        items: [
          'Process manager with validation, six sample datasets, random generator, CSV import and export.',
          'History saved per account; compare up to 8 runs; PDF report and CSV exports.',
        ],
      },
      {
        heading: 'Accounts, help and installer',
        items: [
          'Local accounts (scrypt hashes, lockout, recovery code), Continue with Google and guest mode; “Remember me” encrypted with Windows DPAPI.',
          '13-step guided tour, illustrated user manual (PDF), light and dark themes.',
          'Per-user Windows installer (no administrator rights) with a published SHA-256 checksum.',
        ],
      },
      {
        heading: 'Quality',
        items: [
          '414 automated tests; 7,500 random workloads cross-checked against independent reference schedulers.',
          '113/113 QA checks in 15 scenarios; dependencies audited with pip-audit before each build.',
        ],
      },
    ],
  },
];

export const technologies = {
  app: [
    { name: 'Python', logo: 'python', role: 'Language (3.12+)' },
    { name: 'PySide6 (Qt)', logo: 'qt', role: 'Desktop interface' },
    { name: 'Matplotlib', logo: 'matplotlib', role: 'Charts and Gantt chart' },
    { name: 'SQLite', logo: 'sqlite', role: 'Local storage' },
    { name: 'ReportLab', logo: null, role: 'PDF reports' },
    { name: 'pytest', logo: 'pytest', role: '414 automated tests' },
  ],
  website: [
    { name: 'React', logo: 'react', role: 'User interface' },
    { name: 'Vite', logo: 'vite', role: 'Build tool' },
  ],
};

export const manual = {
  href: '/docs/User_Manual.pdf',
  label: 'User Manual (PDF)',
};

export const nav = [
  { to: '/features', label: 'Features' },
  { to: '/download', label: 'Download' },
  { to: '/guide', label: 'Guide' },
  { to: '/faq', label: 'FAQ' },
  { to: '/changelog', label: 'Changelog' },
  { to: '/developer', label: 'Developer' },
];

export const pageMeta = {
  '/': {
    title: 'CPU Scheduling Simulator — free CPU scheduling simulator for Windows',
    description:
      'Free, open-source Windows app for learning CPU scheduling: FCFS, SJF, SRTF, Round Robin, Priority and MLFQ with an interactive Gantt chart, playback, metrics and fairness analysis.',
  },
  '/features': {
    title: 'Features — CPU Scheduling Simulator',
    description:
      'Seven scheduling algorithms, interactive Gantt chart and playback, performance and fairness analysis, Algorithm Battle, quantum sweep, history and PDF reports.',
  },
  '/download': {
    title: `Download for Windows — CPU Scheduling Simulator ${latest.version}`,
    description: `Download CPU Scheduling Simulator ${latest.version} for Windows 10 and 11 (64-bit). ${formatSize(latest.sizeBytes)}, no administrator rights, SHA-256 checksum published.`,
  },
  '/guide': {
    title: 'Guide — CPU Scheduling Simulator',
    description:
      'Quick start, what each page of the app does, keyboard tips and the illustrated user manual.',
  },
  '/faq': {
    title: 'FAQ — CPU Scheduling Simulator',
    description:
      'Answers about the Windows scheduler, privacy, the SmartScreen warning, Python, Google sign-in, data location, updates and platforms.',
  },
  '/changelog': {
    title: 'Changelog — CPU Scheduling Simulator',
    description: 'Release notes for every version of CPU Scheduling Simulator.',
  },
  '/developer': {
    title: 'Developer — CPU Scheduling Simulator',
    description:
      'About Huzaifa Ali, the developer of CPU Scheduling Simulator, and the technologies used.',
  },
  '/privacy': {
    title: 'Privacy — CPU Scheduling Simulator',
    description:
      'The app keeps all data on your PC and has no telemetry. This website uses no cookies, analytics or third-party scripts.',
  },
  '/security': {
    title: 'Security — CPU Scheduling Simulator',
    description:
      'Verify the installer checksum, why it is unsigned, how accounts are protected and how to report a problem.',
  },
  '/license': {
    title: 'License — CPU Scheduling Simulator',
    description: 'CPU Scheduling Simulator is released under the MIT licence.',
  },
};

/** schema.org SoftwareApplication for the home page (also written into the static HTML). */
export function softwareJsonLd() {
  return {
    '@context': 'https://schema.org',
    '@type': 'SoftwareApplication',
    name: product.name,
    description: product.description,
    operatingSystem: 'Windows 10, Windows 11',
    applicationCategory: 'EducationalApplication',
    softwareVersion: latest.version,
    datePublished: latest.date,
    fileSize: formatSize(latest.sizeBytes),
    license: 'https://opensource.org/licenses/MIT',
    url: `${site.url}/`,
    downloadUrl: downloadUrl(),
    image: `${site.url}/og-image.png`,
    screenshot: `${site.url}/screenshots/light_simulation-2x.png`,
    author: { '@type': 'Person', name: developer.name, url: developer.github },
    offers: { '@type': 'Offer', price: '0', priceCurrency: 'USD' },
  };
}
