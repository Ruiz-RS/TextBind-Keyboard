import { Hero } from "@/components/Hero";
import { Navbar } from "@/components/Navbar";
import { Partners } from "@/components/Partners";

export default function HomePage() {
  return (
    <div className="starfield relative min-h-screen overflow-hidden">
      <Navbar />
      <main>
        <Hero />
        <section id="flujo" className="mx-auto max-w-5xl px-6 pb-20">
          <div className="rounded-3xl border border-white/10 bg-gradient-to-b from-white/[0.04] to-transparent p-8 sm:p-10">
            <h2 className="text-xl font-semibold tracking-tight text-white sm:text-2xl">
              Listo en tres pasos
            </h2>
            <div className="mt-6 grid grid-cols-1 gap-6 sm:grid-cols-3">
              <div>
                <span className="text-xs font-semibold tracking-widest text-purple-400">01</span>
                <p className="mt-1 font-medium text-white">Instala el asistente</p>
                <p className="mt-1 text-sm text-zinc-400">
                  Ejecuta <code className="text-purple-300">TextBind-Keyboard-Setup.exe</code> una sola vez.
                </p>
              </div>
              <div>
                <span className="text-xs font-semibold tracking-widest text-purple-400">02</span>
                <p className="mt-1 font-medium text-white">Asigna tecla y texto</p>
                <p className="mt-1 text-sm text-zinc-400">
                  Captura tu combinación favorita y define si envía Enter al terminar.
                </p>
              </div>
              <div>
                <span className="text-xs font-semibold tracking-widest text-purple-400">03</span>
                <p className="mt-1 font-medium text-white">Minimiza y olvídate</p>
                <p className="mt-1 text-sm text-zinc-400">
                  Cierra el panel para enviarlo a la bandeja; seguirá activo tras reiniciar tu PC.
                </p>
              </div>
            </div>
          </div>
        </section>
        <Partners />
      </main>
    </div>
  );
}
