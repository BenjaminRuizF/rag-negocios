/** Simple brand mark: a document with a highlighted line, reused in the
 * header and in the accent panels of the access/admin screens. */
export function Logo() {
  return (
    <svg className="logo" width="28" height="28" viewBox="0 0 28 28" fill="none" aria-hidden="true">
      <rect x="4" y="2" width="20" height="24" rx="3" fill="currentColor" />
      <rect x="8" y="16" width="12" height="3" rx="1.5" className="logo-acento" />
    </svg>
  );
}
