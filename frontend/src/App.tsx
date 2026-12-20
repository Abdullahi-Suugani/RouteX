import { useEffect, useState } from 'react'
import { apiRequest } from './lib/api'

const technologies = ['React', 'TypeScript', 'Vite', 'Tailwind CSS']

type ApiRootResponse = {
  message: string
  status: string
}

function App() {
  const [apiStatus, setApiStatus] = useState('Checking backend API...')
  const [apiError, setApiError] = useState(false)

  useEffect(() => {
    let isCurrent = true

    apiRequest<ApiRootResponse>('/')
      .then((response) => {
        if (isCurrent) {
          setApiStatus(`${response.message} (status: ${response.status})`)
        }
      })
      .catch((error: unknown) => {
        if (isCurrent) {
          setApiError(true)
          setApiStatus(
            error instanceof Error ? error.message : 'Could not connect to API',
          )
        }
      })

    return () => {
      isCurrent = false
    }
  }, [])

  return (
    <main className="relative isolate flex min-h-screen items-center justify-center overflow-hidden bg-[#07111f] px-5 py-12 text-slate-100 sm:px-8">
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -top-40 left-1/2 -z-10 h-96 w-96 -translate-x-1/2 rounded-full bg-blue-500/15 blur-3xl"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -bottom-48 -right-36 -z-10 h-96 w-96 rounded-full bg-cyan-500/10 blur-3xl"
      />

      <section className="w-full max-w-3xl rounded-3xl border border-slate-700/70 bg-slate-900/75 px-6 py-12 text-center shadow-2xl shadow-black/30 sm:px-12 sm:py-16">
        <div className="mx-auto mb-8 flex h-14 w-14 items-center justify-center rounded-2xl bg-blue-500/15 text-blue-400 ring-1 ring-inset ring-blue-400/25">
          <svg
            aria-hidden="true"
            className="h-7 w-7"
            fill="none"
            viewBox="0 0 24 24"
          >
            <path
              d="M5 18.5h5.5a3 3 0 0 0 0-6H8.5a3 3 0 0 1 0-6H19M15 5l4 1.5L15 8"
              stroke="currentColor"
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth="1.8"
            />
            <circle cx="5" cy="18.5" r="1.5" fill="currentColor" />
          </svg>
        </div>

        <p className="mb-3 text-sm font-semibold uppercase tracking-[0.24em] text-blue-400">
          RouteX
        </p>
        <h1 className="text-4xl font-bold tracking-tight text-white sm:text-6xl">
          RouteX
        </h1>
        <p className="mx-auto mt-4 max-w-xl text-base leading-7 text-slate-300 sm:text-lg">
          Logistics and Fleet Management System
        </p>

        <div
          aria-live="polite"
          className="mx-auto mt-9 inline-flex items-center gap-2.5 rounded-full border border-emerald-400/20 bg-emerald-400/10 px-4 py-2 text-sm font-medium text-emerald-300"
        >
          <span
            aria-hidden="true"
            className="h-2 w-2 rounded-full bg-emerald-400 shadow-[0_0_10px_rgba(52,211,153,0.65)]"
          />
          Frontend is running successfully
        </div>

        <p
          aria-live="polite"
          className={`mt-4 text-sm ${apiError ? 'text-rose-300' : 'text-slate-400'}`}
        >
          {apiStatus}
        </p>

        <ul className="mt-10 flex flex-wrap justify-center gap-2.5">
          {technologies.map((technology) => (
            <li
              className="rounded-full border border-slate-700 bg-slate-800/80 px-4 py-2 text-sm font-medium text-slate-300"
              key={technology}
            >
              {technology}
            </li>
          ))}
        </ul>
      </section>
    </main>
  )
}

export default App
