"use client";

import { useEffect } from "react";
import { usePathname } from "next/navigation";
import { AnimatePresence, motion } from "framer-motion";
import { connection, loadCatalogue, refresh } from "@/lib/airec";
import { pointed, toast } from "@/lib/desk";
import { useValue } from "@/lib/store";
import { Mark } from "./Brand";
import Connect from "./Connect";
import Rail from "./Rail";
import Side from "./Side";

const POLL_MS = 2000;
const TOAST_MS = 6000;

function Toast() {
  const message = useValue(toast);
  const id = message?.id;
  useEffect(() => {
    if (!id) return;
    const timer = setTimeout(() => toast.set(null), TOAST_MS);
    return () => clearTimeout(timer);
  }, [id]);
  return (
    <div
      role="status"
      className="fixed z-50 inset-x-0 bottom-20 md:bottom-6 flex justify-center px-4 pointer-events-none"
    >
      <AnimatePresence mode="wait">
        {message && (
          <motion.p
            key={id}
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: 8 }}
            className="pointer-events-auto flex items-center gap-4 rounded-2xl bg-neutral-900 px-5 py-3.5 text-sm font-bold text-white shadow-xl"
          >
            {message.text}
            {message.undo && (
              <button
                type="button"
                onClick={() => {
                  message.undo();
                  toast.set(null);
                }}
                className="text-cyan-300 underline underline-offset-4 cursor-pointer"
              >
                Undo
              </button>
            )}
          </motion.p>
        )}
      </AnimatePresence>
    </div>
  );
}

/** The colours of the match rings. */
const MatchGradient = () => (
  <svg className="absolute w-0 h-0" aria-hidden>
    <linearGradient id="match" x1="0" y1="0" x2="1" y2="1">
      <stop stopColor="#0891b2" />
      <stop offset="1" stopColor="#e11d48" />
    </linearGradient>
  </svg>
);

/** Everything around the pages. Without a connection to AiREC it asks for the API key instead. */
export default function Shell({ children }) {
  const link = useValue(connection);
  const path = usePathname();
  const waiting = link?.unreachable || Object.values(link?.models || {}).some((model) => model.status === "training");

  useEffect(() => {
    refresh();
    loadCatalogue();
    window.addEventListener("focus", refresh);
    return () => window.removeEventListener("focus", refresh);
  }, []);

  useEffect(() => {
    if (!waiting) return;
    const timer = setInterval(refresh, POLL_MS);
    return () => clearInterval(timer);
  }, [waiting]);

  useEffect(() => pointed.set(null), [path]); // what it pointed at is gone

  if (!link) {
    return (
      <div className="min-h-screen grid place-items-center" role="status" aria-label="Opening">
        <Mark className="animate-pulse" />
      </div>
    );
  }
  if (!link.connected) return <Connect key={link.keyEnd} link={link} />;
  return (
    <div className="md:pl-[72px] max-md:pb-20">
      <MatchGradient />
      <Rail link={link} />
      <div className="max-w-6xl xl:max-w-7xl mx-auto px-5 lg:px-10 py-6 grid gap-5 lg:gap-8 lg:grid-cols-[minmax(0,1fr)_380px] xl:grid-cols-[minmax(0,1fr)_430px] items-start">
        <main className="max-lg:contents lg:space-y-6 lg:min-w-0 lg:only:col-span-2">{children}</main>
        <Side />
      </div>
      <Toast />
    </div>
  );
}
