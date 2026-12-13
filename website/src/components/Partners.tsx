export function Partners() {
  return (
    <section
      id="compatibilidad"
      className="mx-auto max-w-5xl border-t border-white/10 px-6 py-16 text-center"
    >
      <p className="text-xs font-medium uppercase tracking-[0.2em] text-zinc-500">
        Compatible con tus flujos de trabajo diarios
      </p>

      <div className="mt-10 grid grid-cols-2 items-center justify-items-center gap-8 sm:grid-cols-3 md:grid-cols-5">
        <div className="flex items-center gap-2 text-white opacity-70 transition-opacity hover:opacity-100">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
            <path d="M3 3h8.5v8.5H3V3zm9.5 0H21v8.5h-8.5V3zM3 12.5h8.5V21H3v-8.5zm9.5 0H21V21h-8.5v-8.5z" />
          </svg>
          <span className="text-sm font-semibold tracking-tight">Windows 11</span>
        </div>

        <div className="flex items-center gap-2 text-white opacity-70 transition-opacity hover:opacity-100">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
            <path d="M16 18l6-6-6-6M8 6l-6 6 6 6" />
          </svg>
          <span className="text-sm font-semibold tracking-tight">VS Code</span>
        </div>

        <div className="flex items-center gap-2 text-white opacity-70 transition-opacity hover:opacity-100">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
            <rect x="3" y="5" width="18" height="14" rx="2" />
            <path d="M7 10l3 2-3 2M12 14h5" />
          </svg>
          <span className="text-sm font-semibold tracking-tight">PowerShell</span>
        </div>

        <div className="flex items-center gap-2 text-white opacity-70 transition-opacity hover:opacity-100">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
            <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
          </svg>
          <span className="text-sm font-semibold tracking-tight">Discord &amp; Slack</span>
        </div>

        <div className="col-span-2 flex items-center gap-2 text-white opacity-70 transition-opacity hover:opacity-100 sm:col-span-1">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
            <circle cx="12" cy="12" r="9" />
            <path d="M3.6 9h16.8M3.6 15h16.8" />
          </svg>
          <span className="text-sm font-semibold tracking-tight">Navegadores</span>
        </div>
      </div>
    </section>
  );
}
