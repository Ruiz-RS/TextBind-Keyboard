const REPO_URL = "https://github.com/Ruiz-RS/TextBind-Keyboard";

export function Hero() {
  return (
    <section className="relative mx-auto flex max-w-5xl flex-col items-center px-6 pb-20 pt-24 text-center sm:pt-32">
      {/* Arco de luz degradada en púrpura neón y azul profundo */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -top-24 left-1/2 -z-10 h-[420px] w-[760px] -translate-x-1/2 rounded-full opacity-70 blur-3xl"
        style={{
          background:
            "radial-gradient(ellipse at center, rgba(168,85,247,0.42) 0%, rgba(59,130,246,0.24) 45%, rgba(3,0,20,0) 75%)",
        }}
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute top-10 left-1/2 -z-10 h-64 w-[92%] max-w-3xl -translate-x-1/2 rounded-[100%] border-t border-purple-400/35 bg-gradient-to-b from-purple-600/10 via-blue-900/5 to-transparent"
      />

      <h1 className="max-w-4xl bg-gradient-to-r from-white via-purple-200 to-blue-300 bg-clip-text text-4xl font-bold tracking-tight text-transparent sm:text-6xl lg:text-7xl">
        Tu teclado, convertido en automatización instantánea.
      </h1>

      <p className="mt-6 max-w-2xl text-base leading-relaxed text-slate-300 sm:text-lg">
        Asigna textos largos, respuestas frecuentes o comandos a cualquier tecla o combinación en Windows.
        TextBind Keyboard vive en tu bandeja del sistema, arranca con tu PC y responde en milisegundos.
      </p>

      <div className="mt-10 flex flex-col items-center gap-4 sm:flex-row">
        <a
          href={`${REPO_URL}/releases/latest`}
          target="_blank"
          rel="noreferrer"
          className="inline-flex items-center justify-center rounded-xl bg-purple-600 px-7 py-3.5 text-sm font-semibold text-white shadow-[0_0_25px_rgba(168,85,247,0.45)] transition-all hover:bg-purple-500 hover:shadow-[0_0_32px_rgba(168,85,247,0.65)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-purple-400"
        >
          Descargar Instalador (.exe)
        </a>

        <a
          href={REPO_URL}
          target="_blank"
          rel="noreferrer"
          className="inline-flex items-center justify-center rounded-xl border border-white/20 bg-white/[0.04] px-7 py-3.5 text-sm font-semibold text-slate-100 backdrop-blur-sm transition-all hover:border-white/35 hover:bg-white/[0.08] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-purple-400"
        >
          Ver código en GitHub
        </a>
      </div>

      {/* Características clave con espacio negativo limpio */}
      <div
        id="caracteristicas"
        className="mt-24 grid w-full grid-cols-1 gap-6 text-left sm:grid-cols-3"
      >
        <div className="rounded-2xl border border-white/10 bg-white/[0.02] p-6 backdrop-blur-sm">
          <div className="mb-3 h-2 w-10 rounded-full bg-gradient-to-r from-purple-500 to-blue-500" />
          <h2 className="text-base font-semibold text-white">Captura de teclas real</h2>
          <p className="mt-2 text-sm leading-relaxed text-zinc-400">
            Presiona cualquier tecla o combinación y asígnala al instante desde el panel de control.
          </p>
        </div>

        <div className="rounded-2xl border border-white/10 bg-white/[0.02] p-6 backdrop-blur-sm">
          <div className="mb-3 h-2 w-10 rounded-full bg-gradient-to-r from-purple-500 to-blue-500" />
          <h2 className="text-base font-semibold text-white">Bandeja e inicio con Windows</h2>
          <p className="mt-2 text-sm leading-relaxed text-zinc-400">
            Al cerrar la ventana se minimiza junto al reloj y arranca automáticamente al encender tu PC.
          </p>
        </div>

        <div className="rounded-2xl border border-white/10 bg-white/[0.02] p-6 backdrop-blur-sm">
          <div className="mb-3 h-2 w-10 rounded-full bg-gradient-to-r from-purple-500 to-blue-500" />
          <h2 className="text-base font-semibold text-white">Pegado inteligente o escritura</h2>
          <p className="mt-2 text-sm leading-relaxed text-zinc-400">
            Conserva tildes, ñ y saltos de línea restaurando tu portapapeles, o simula tecla por tecla.
          </p>
        </div>
      </div>
    </section>
  );
}
