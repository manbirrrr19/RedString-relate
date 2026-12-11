/**
 * High-DPI inline SVG data-URI sprites for pinned detective corkboard artifacts:
 * - Person: Polaroid case photo with blue 3D pushpin
 * - Organization: Stamped manila folder tab card with violet/brass 3D pushpin
 * - Event: Vintage perforated date/ticket slip with amber 3D pushpin
 * - Claim: Yellow sticky note with teal 3D pushpin (or red-stamped CONFLICT slip!)
 * - Document: Torn newsprint clipping with silver thumbtack
 */

function toDataUri(svg: string): string {
  return `data:image/svg+xml;utf8,${encodeURIComponent(svg.trim())}`;
}

function pushpinSvg(cx: number, cy: number, main: string, highlight: string, dark: string): string {
  return `
    <!-- Pin shadow on paper -->
    <ellipse cx="${cx + 3}" cy="${cy + 5}" rx="7.5" ry="4.2" fill="rgba(0,0,0,0.38)"/>
    <!-- Metallic pin neck -->
    <circle cx="${cx}" cy="${cy + 1.5}" r="5.5" fill="${dark}"/>
    <!-- Glossy 3D plastic pin head -->
    <circle cx="${cx}" cy="${cy}" r="6.8" fill="${main}" stroke="${dark}" stroke-width="1"/>
    <circle cx="${cx - 2}" cy="${cy - 2}" r="2.2" fill="${highlight}" opacity="0.85"/>
  `;
}

export const PIN_SPRITES = {
  // Person: Vintage Polaroid case photo
  person: toDataUri(`
    <svg xmlns="http://www.w3.org/2000/svg" width="76" height="86" viewBox="0 0 76 86">
      <defs>
        <filter id="sh" x="-15%" y="-10%" width="135%" height="135%">
          <feDropShadow dx="2" dy="4" stdDeviation="2.5" flood-color="#000" flood-opacity="0.52"/>
        </filter>
        <linearGradient id="pg" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stop-color="#f5d08a" stop-opacity="0.28"/>
          <stop offset="100%" stop-color="#0f172a" stop-opacity="0.65"/>
        </linearGradient>
      </defs>
      <g filter="url(#sh)">
        <!-- Polaroid cream paper -->
        <rect x="9" y="13" width="58" height="66" rx="2.5" fill="#f5ecd9" stroke="#d4c3a3" stroke-width="1.2"/>
        <!-- Sepia-noir photo window -->
        <rect x="14" y="19" width="48" height="42" rx="1" fill="#2a3545"/>
        <rect x="14" y="19" width="48" height="42" rx="1" fill="url(#pg)" opacity="0.35"/>
        <!-- Subtle mugshot/silhouette bust -->
        <circle cx="38" cy="34" r="9.5" fill="#93b4d8" opacity="0.88"/>
        <path d="M21 60 C22 48, 30 45, 38 45 C46 45, 54 48, 55 60 Z" fill="#6f94bd" opacity="0.88"/>
        <!-- Subtle vintage scanlines / handwritten note bar at Polaroid bottom -->
        <line x1="20" y1="70" x2="56" y2="70" stroke="#9e8a6b" stroke-width="1.5" stroke-linecap="round" opacity="0.55"/>
      </g>
      ${pushpinSvg(38, 12, '#3b82f6', '#bfdbfe', '#1d4ed8')}
    </svg>
  `),

  // Organization: Manila Case Folder Tab
  organization: toDataUri(`
    <svg xmlns="http://www.w3.org/2000/svg" width="84" height="72" viewBox="0 0 84 72">
      <defs>
        <filter id="sh" x="-15%" y="-10%" width="135%" height="135%">
          <feDropShadow dx="2" dy="4" stdDeviation="2.5" flood-color="#000" flood-opacity="0.52"/>
        </filter>
        <linearGradient id="pg" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stop-color="#f5d08a" stop-opacity="0.28"/>
          <stop offset="100%" stop-color="#0f172a" stop-opacity="0.65"/>
        </linearGradient>
      </defs>
      <g filter="url(#sh)">
        <!-- Back folder tab -->
        <path d="M8 20 L8 15 Q8 12 11 12 L34 12 Q37 12 39 15 L42 20 Z" fill="#d9be8d"/>
        <!-- Main manila folder body -->
        <rect x="8" y="18" width="68" height="46" rx="3" fill="#ebd5a7" stroke="#c2a36b" stroke-width="1.2"/>
        <!-- Dossier lines -->
        <line x1="16" y1="30" x2="46" y2="30" stroke="#7c5d36" stroke-width="2" stroke-linecap="round" opacity="0.65"/>
        <line x1="16" y1="38" x2="66" y2="38" stroke="#9c7e52" stroke-width="1.4" stroke-linecap="round" opacity="0.5"/>
        <line x1="16" y1="45" x2="58" y2="45" stroke="#9c7e52" stroke-width="1.4" stroke-linecap="round" opacity="0.5"/>
        <!-- Small red stamp box -->
        <rect x="49" y="50" width="20" height="8" rx="1" fill="none" stroke="#b91c1c" stroke-width="1.1" opacity="0.7"/>
        <line x1="52" y1="54" x2="66" y2="54" stroke="#b91c1c" stroke-width="1.2" opacity="0.7"/>
      </g>
      ${pushpinSvg(42, 13, '#8b5cf6', '#ddd6fe', '#5b21b6')}
    </svg>
  `),

  // Event: Vintage Date / Incident Ticket Slip
  event: toDataUri(`
    <svg xmlns="http://www.w3.org/2000/svg" width="80" height="72" viewBox="0 0 80 72">
      <defs>
        <filter id="sh" x="-15%" y="-10%" width="135%" height="135%">
          <feDropShadow dx="2" dy="4" stdDeviation="2.5" flood-color="#000" flood-opacity="0.52"/>
        </filter>
        <linearGradient id="pg" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stop-color="#f5d08a" stop-opacity="0.28"/>
          <stop offset="100%" stop-color="#0f172a" stop-opacity="0.65"/>
        </linearGradient>
      </defs>
      <g filter="url(#sh)">
        <!-- Vintage ticket shape with side notches -->
        <path d="M10 16 H70 V32 A5 5 0 0 0 70 42 V58 H10 V42 A5 5 0 0 0 10 32 Z" fill="#f7e8c4" stroke="#c89b52" stroke-width="1.4"/>
        <!-- Header stripe -->
        <rect x="11" y="17" width="58" height="11" fill="#b45309" opacity="0.88"/>
        <!-- Inner date / timeline lines -->
        <circle cx="25" cy="41" r="6.5" fill="none" stroke="#92400e" stroke-width="1.6"/>
        <path d="M25 37.5 V41 L28 43" fill="none" stroke="#92400e" stroke-width="1.5" stroke-linecap="round"/>
        <line x1="37" y1="38" x2="62" y2="38" stroke="#78350f" stroke-width="2" stroke-linecap="round" opacity="0.7"/>
        <line x1="37" y1="45" x2="56" y2="45" stroke="#92400e" stroke-width="1.5" stroke-linecap="round" opacity="0.55"/>
      </g>
      ${pushpinSvg(40, 13, '#f59e0b', '#fef3c7', '#b45309')}
    </svg>
  `),

  // Claim: Yellow Detective Sticky Note
  claim: toDataUri(`
    <svg xmlns="http://www.w3.org/2000/svg" width="72" height="74" viewBox="0 0 72 74">
      <defs>
        <filter id="sh" x="-15%" y="-10%" width="135%" height="135%">
          <feDropShadow dx="2" dy="4" stdDeviation="2.5" flood-color="#000" flood-opacity="0.48"/>
        </filter>
      </defs>
      <g filter="url(#sh)">
        <!-- Sticky note with folded bottom-right corner -->
        <path d="M10 14 H62 V54 L51 65 H10 Z" fill="#fef08a" stroke="#eab308" stroke-width="1.1"/>
        <path d="M51 65 V54 H62 Z" fill="#facc15"/>
        <!-- Handwritten note lines -->
        <line x1="17" y1="29" x2="54" y2="29" stroke="#713f12" stroke-width="1.8" stroke-linecap="round" opacity="0.6"/>
        <line x1="17" y1="38" x2="50" y2="38" stroke="#713f12" stroke-width="1.6" stroke-linecap="round" opacity="0.5"/>
        <line x1="17" y1="47" x2="43" y2="47" stroke="#713f12" stroke-width="1.6" stroke-linecap="round" opacity="0.5"/>
      </g>
      ${pushpinSvg(36, 12, '#14b8a6', '#ccfbf1', '#0f766e')}
    </svg>
  `),

  // Contradicted Claim: Red-Stamped Conflict Sticky Note
  claimConflict: toDataUri(`
    <svg xmlns="http://www.w3.org/2000/svg" width="76" height="76" viewBox="0 0 76 76">
      <defs>
        <filter id="sh" x="-15%" y="-10%" width="135%" height="135%">
          <feDropShadow dx="2" dy="4" stdDeviation="2.5" flood-color="#000" flood-opacity="0.58"/>
        </filter>
      </defs>
      <g filter="url(#sh)">
        <path d="M10 14 H66 V55 L54 67 H10 Z" fill="#fee2e2" stroke="#dc2626" stroke-width="1.8"/>
        <path d="M54 67 V55 H66 Z" fill="#fca5a5"/>
        <!-- Bold tilted red stamp -->
        <g transform="rotate(-11 38 41)">
          <rect x="14" y="31" width="48" height="19" rx="2" fill="none" stroke="#b91c1c" stroke-width="2"/>
          <text x="38" y="44" text-anchor="middle" font-family="monospace" font-weight="800" font-size="9.5" fill="#b91c1c" letter-spacing="0.8">CONFLICT</text>
        </g>
      </g>
      ${pushpinSvg(38, 12, '#ef4444', '#fecaca', '#991b1b')}
    </svg>
  `),

  // Document: Torn Newspaper / Filing Clipping
  document: toDataUri(`
    <svg xmlns="http://www.w3.org/2000/svg" width="72" height="80" viewBox="0 0 72 80">
      <defs>
        <filter id="sh" x="-15%" y="-10%" width="135%" height="135%">
          <feDropShadow dx="2" dy="4" stdDeviation="2.5" flood-color="#000" flood-opacity="0.5"/>
        </filter>
      </defs>
      <g filter="url(#sh)">
        <!-- Torn paper clipping -->
        <path d="M12 14 H60 V64 L54 69 L47 64 L40 70 L33 64 L25 69 L18 64 L12 68 Z" fill="#e7e1d2" stroke="#b5aa94" stroke-width="1.1"/>
        <!-- Newspaper masthead & columns -->
        <rect x="17" y="23" width="38" height="5" rx="1" fill="#3f372d" opacity="0.82"/>
        <line x1="17" y1="34" x2="34" y2="34" stroke="#5c5245" stroke-width="1.5" opacity="0.65"/>
        <line x1="17" y1="40" x2="34" y2="40" stroke="#5c5245" stroke-width="1.5" opacity="0.55"/>
        <line x1="17" y1="46" x2="34" y2="46" stroke="#5c5245" stroke-width="1.5" opacity="0.55"/>
        <line x1="17" y1="52" x2="31" y2="52" stroke="#5c5245" stroke-width="1.5" opacity="0.55"/>
        <rect x="38" y="33" width="17" height="19" rx="1" fill="#a89d8a" opacity="0.65"/>
      </g>
      ${pushpinSvg(36, 12, '#94a3b8', '#f8fafc', '#475569')}
    </svg>
  `),
};
