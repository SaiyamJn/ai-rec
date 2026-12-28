import { ChevronDown, Loader2 } from "lucide-react";

export const PageTitle = ({ title, children }) => (
  <header className="space-y-2 max-lg:order-1">
    <h1 className="font-main text-4xl lg:text-5xl font-bold tracking-tight text-balance text-neutral-900">{title}</h1>
    <p className="max-w-2xl leading-relaxed text-slate-600">{children}</p>
  </header>
);

export const Panel = ({ id, title, className = "", children }) => (
  <section
    id={id}
    className={`min-w-0 scroll-mt-6 bg-white rounded-3xl border border-slate-200 shadow-sm p-5 sm:p-6 ${className}`}
  >
    {title && <h2 className="mb-4 font-main text-xl font-bold tracking-tight text-neutral-900">{title}</h2>}
    {children}
  </section>
);

const CONTROL =
  "w-full px-4 py-3 border border-slate-200 rounded-2xl shadow-sm bg-white text-sm text-slate-900 focus:outline-none focus:ring-2 focus:ring-cyan-400";
const LABEL = "block text-sm font-bold text-slate-800 mb-1.5";

export const Field = ({ label, hint, ...props }) => (
  <label className="block">
    <span className={LABEL}>{label}</span>
    <input {...props} className={CONTROL} />
    {hint && <span className="block text-xs text-slate-600 mt-1.5">{hint}</span>}
  </label>
);

export const Select = ({ label, children, ...props }) => (
  <label className="block min-w-0 flex-1">
    <span className={LABEL}>{label}</span>
    <span className="relative block">
      <select {...props} className={`${CONTROL} appearance-none pr-10 cursor-pointer`}>
        {children}
      </select>
      <ChevronDown className="absolute right-3 top-1/2 -translate-y-1/2 w-5 h-5 text-slate-500 pointer-events-none" />
    </span>
  </label>
);

const LOOKS = {
  primary:
    "bg-gradient-to-br from-rose-800 via-neutral-900 to-cyan-900 hover:from-rose-700 hover:to-cyan-700 text-white",
  secondary: "bg-white border border-slate-300 hover:border-cyan-400 text-slate-700",
};

export const Button = ({ look = "primary", small = false, Icon, loading, className = "", children, ...props }) => {
  const Glyph = loading ? Loader2 : Icon;
  return (
    <button
      type="button"
      {...props}
      disabled={loading || props.disabled}
      className={`inline-flex items-center justify-center gap-2 font-bold transition-all enabled:active:scale-95 cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed ${small ? "px-3.5 py-2 rounded-xl text-xs" : "px-5 py-3 rounded-2xl text-sm"} ${LOOKS[look]} ${className}`}
    >
      {Glyph && <Glyph className={`w-4 h-4 ${loading ? "animate-spin" : ""}`} />}
      {children}
    </button>
  );
};

export const TextButton = ({ className = "", ...props }) => (
  <button
    type="button"
    {...props}
    className={`text-sm font-bold text-cyan-800 underline underline-offset-4 cursor-pointer ${className}`}
  />
);

/** Buttons of which one is on. `options` is { id: { label, Icon } }. */
export const Choices = ({ label, options, current, onChange }) => (
  <div>
    <p className={LABEL}>{label}</p>
    <div role="group" aria-label={label} className="flex flex-wrap gap-2">
      {Object.entries(options).map(([id, { label: text, Icon }]) => (
        <button
          key={id}
          type="button"
          aria-pressed={current === id}
          onClick={() => onChange(id)}
          className={`inline-flex items-center gap-2 px-3.5 py-2 rounded-xl border text-sm font-bold transition-colors cursor-pointer ${
            current === id
              ? "bg-gradient-to-br from-rose-800 via-neutral-900 to-cyan-900 border-transparent text-white"
              : "bg-white border-slate-200 text-slate-700 hover:border-cyan-400"
          }`}
        >
          {Icon && <Icon className="w-4 h-4" />}
          {text}
        </button>
      ))}
    </div>
  </div>
);

export const Problem = ({ children }) => (
  <p role="alert" className="rounded-2xl bg-rose-50 border border-rose-200 px-4 py-3 text-sm text-rose-900 break-words">
    {children}
  </p>
);

export const Empty = ({ children }) => (
  <div className="rounded-2xl border-2 border-dashed border-slate-200 px-5 py-8 text-center text-sm text-slate-600 space-y-3">
    {children}
  </div>
);
