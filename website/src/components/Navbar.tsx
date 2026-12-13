"use client";

import { useState } from "react";

const REPO_URL = "https://github.com/Ruiz-RS/TextBind-Keyboard";

export function Navbar() {
  const [open, setOpen] = useState(false);

  return (
    <header className="relative z-30 mx-auto w-full max-w-6xl px-6 pt-6">
      <nav
        aria-label="Navegación principal"
        className="flex items-center justify-between rounded-2xl border border-white/10 bg-white/[0.03] px-5 py-3 backdrop-blur-md"
      >
        {/* Izquierda: Logotipo con icono de red/nodo minimalista */}
        <a
          href="#"
          className="flex items-center gap-3 rounded-lg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-purple-400"
        >
          <svg
            width="28"
            height="28"
            viewBox="0 0 28 28"
            fill="none"
            aria-hidden="true"
            className="shrink-0"
          >
            <rect
              x="1.5"
              y="1.5"
              width="25"
              height="25"
              rx="7"
              stroke="url(#tb-grad)"
              strokeWidth="1.75"
            />
            <circle cx="9" cy="10" r="2" fill="#A855F7" />
            <circle cx="19" cy="10" r="2" fill="#3B82F6" />
            <circle cx="14" cy="18.5" r="2.2" fill="#F8FAFC" />
            <path
              d="M10.7 11.1L13.1 16.6M17.3 11.1L14.9 16.6M11 10H17"
              stroke="url(#tb-grad)"
              strokeWidth="1.4"
              strokeLinecap="round"
            />
            <defs>
              <linearGradient id="tb-grad" x1="2" y1="2" x2="26" y2="26" gradientUnits="userSpaceOnUse">
                <stop stopColor="#A855F7" />
                <stop offset="1" stopColor="#3B82F6" />
              </linearGradient>
            </defs>
          </svg>
          <span className="text-sm font-semibold tracking-tight text-white sm:text-base">
            TextBind <span className="text-purple-400">Keyboard</span>
          </span>
        </a>

        {/* Centro: Navegación principal */}
        <div className="hidden items-center gap-8 text-sm text-zinc-400 md:flex">
          <a
            href="#caracteristicas"
            className="transition-colors hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-purple-400"
          >
            Características
          </a>
          <a
            href="#flujo"
            className="transition-colors hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-purple-400"
          >
            Cómo funciona
          </a>
          <a
            href="#compatibilidad"
            className="transition-colors hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-purple-400"
          >
            Compatibilidad
          </a>
        </div>

        {/* Derecha: CTA */}
        <div className="hidden items-center md:flex">
          <a
            href={`${REPO_URL}/releases/latest`}
            target="_blank"
            rel="noreferrer"
            className="rounded-xl border border-purple-400/40 bg-purple-500/15 px-4 py-2 text-xs font-semibold text-purple-100 transition-all hover:border-purple-400/80 hover:bg-purple-500/25 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-purple-400"
          >
            Descargar v2.0
          </a>
        </div>

        {/* Botón móvil */}
        <button
          type="button"
          onClick={() => setOpen((v) => !v)}
          aria-expanded={open}
          aria-label="Abrir menú"
          className="rounded-lg border border-white/10 p-2 text-slate-300 md:hidden focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-purple-400"
        >
          <svg width="20" height="20" viewBox="0 0 20 20" fill="none" aria-hidden="true">
            <path
              d={open ? "M5 5L15 15M15 5L5 15" : "M3 6H17M3 10H17M3 14H17"}
              stroke="currentColor"
              strokeWidth="1.6"
              strokeLinecap="round"
            />
          </svg>
        </button>
      </nav>

      {open && (
        <div className="mt-2 flex flex-col gap-3 rounded-2xl border border-white/10 bg-[#08041C]/95 p-4 text-sm text-zinc-300 backdrop-blur-xl md:hidden">
          <a href="#caracteristicas" onClick={() => setOpen(false)} className="hover:text-white">
            Características
          </a>
          <a href="#flujo" onClick={() => setOpen(false)} className="hover:text-white">
            Cómo funciona
          </a>
          <a href="#compatibilidad" onClick={() => setOpen(false)} className="hover:text-white">
            Compatibilidad
          </a>
          <a
            href={`${REPO_URL}/releases/latest`}
            target="_blank"
            rel="noreferrer"
            className="mt-1 rounded-xl bg-purple-600 px-4 py-2.5 text-center font-semibold text-white"
          >
            Descargar v2.0
          </a>
        </div>
      )}
    </header>
  );
}
