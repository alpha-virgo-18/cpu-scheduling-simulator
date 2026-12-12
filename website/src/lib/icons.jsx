import { createElement } from 'react';
// Only the icons the site uses, so the bundle stays small.
import {
  BarChart3,
  Circle,
  Cpu,
  FileText,
  FlaskConical,
  GaugeCircle,
  History,
  Layers,
  ListChecks,
  Lock,
  PlayCircle,
  Scale,
  ShieldCheck,
  SlidersHorizontal,
  Swords,
  Timer,
  Users,
  WifiOff,
  Code2,
  EyeOff,
} from 'lucide-react';

const ICONS = {
  BarChart3,
  Code2,
  Cpu,
  EyeOff,
  FileText,
  FlaskConical,
  GaugeCircle,
  History,
  Layers,
  ListChecks,
  Lock,
  PlayCircle,
  Scale,
  ShieldCheck,
  SlidersHorizontal,
  Swords,
  Timer,
  Users,
  WifiOff,
};

/** Renders one of the registered lucide icons by name. */
export function AppIcon({ name, ...props }) {
  return createElement(ICONS[name] ?? Circle, props);
}
