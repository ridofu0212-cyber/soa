import type { SVGProps } from "react";

const paths = {
  brand: <><path d="M2 8.5 12 3l10 5.5M4 10h16M5 20h14M3 22h18M7 10v10m5-10v10m5-10v10" /><path d="M10.5 7.4h3" /></>,
  products: <><rect x="3" y="4" width="18" height="16" rx="3" /><path d="M3 9h18m-14 5h4m-4 3h7" /></>,
  wallet: <><path d="M19 8V6a2 2 0 0 0-2.4-2L5 6.5A3 3 0 0 0 3 9v9a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7a3 3 0 0 0-3-3H6" /><path d="M21 12h-4a2 2 0 0 0 0 4h4" /></>,
  history: <><path d="M3 12a9 9 0 1 1 2.6 6.4M3 6v6h6m3-5v5l3 2" /></>,
  user: <><circle cx="12" cy="8" r="3" /><path d="M5 20v-2a5 5 0 0 1 5-5h4a5 5 0 0 1 5 5v2" /></>,
  admin: <><rect x="3.5" y="3.5" width="7" height="7" rx="1.4" /><rect x="13.5" y="3.5" width="7" height="7" rx="1.4" /><rect x="3.5" y="13.5" width="7" height="7" rx="1.4" /><rect x="13.5" y="13.5" width="7" height="7" rx="1.4" /></>,
  arrow: <path d="M4 12h15m-6-6 6 6-6 6" />,
  calendar: <><rect x="3" y="5" width="18" height="16" rx="3" /><path d="M7 3v4m10-4v4M3 10h18m-13 5h2m4 0h2m-8 3h2" /></>,
  shield: <><path d="M12 22s7-3.8 7-10.6V5.8L12 3 5 5.8v5.6C5 18.2 12 22 12 22Z" /><path d="m9 12 2 2 4-4" /></>,
  mail: <><rect x="3" y="5" width="18" height="14" rx="2.5" /><path d="m4 7 8 6 8-6" /></>,
  server: <><rect x="3" y="4" width="18" height="7" rx="2" /><rect x="3" y="13" width="18" height="7" rx="2" /><path d="M7 7.5h.01m0 9h.01m4-9h6m-6 9h6" /></>,
  file: <><path d="M6 3h8l4 4v14H6z" /><path d="M14 3v5h4M9 12h6m-6 4h6" /></>,
  check: <path d="m5 12 4 4L19 6" />,
  menu: <path d="M4 6h16M4 12h16M4 18h16" />,
  close: <path d="m6 6 12 12M6 18 18 6" />,
  exit: <><path d="M10 4H5v16h5m4-12 4 4-4 4m-5-4h9" /></>,
  refresh: <path d="M20 11a8 8 0 0 0-14-4L4 9m0-5v5h5m-5 4a8 8 0 0 0 14 4l2-2m0 5v-5h-5" />,
  alert: <><path d="M10.3 4.4a2 2 0 0 1 3.4 0l7 12A2 2 0 0 1 19 19.5H5a2 2 0 0 1-1.7-3.1z" /><path d="M12 9v4m0 3h.01" /></>,
};

export type IconName = keyof typeof paths;

export function Icon({ name, ...props }: { name: IconName } & SVGProps<SVGSVGElement>) {
  return <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" strokeWidth="1.7"
    strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false" {...props}>{paths[name]}</svg>;
}
