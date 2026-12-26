"use client";

import { useEffect, useEffectEvent, useState } from "react";
import { airec, errorText } from "./airec";

const POLL_MS = 1500;

/**
 * Uploads files and waits until AiREC has trained the models: { name, status, jobs, error }, or null.
 * `onReady` gets the trained models once every one of them has finished.
 */
export default function useTraining(onReady) {
  const [training, setTraining] = useState(null);
  const ready = useEffectEvent(onReady);

  const start = async (name, uploads) => {
    setTraining({ name, status: "uploading" });
    const jobs = [];
    for (const form of uploads) {
      const reply = await airec("models", form);
      if (reply.ok) jobs.push(reply.body);
      else if (!jobs.length) return setTraining({ name, status: "failed", error: errorText(reply) });
    }
    setTraining({ name, status: "training", jobs });
  };

  useEffect(() => {
    if (training?.status !== "training") return;
    const timer = setTimeout(async () => {
      const replies = await Promise.all(training.jobs.map((job) => airec(`models/${job.id}`)));
      const jobs = training.jobs.map((job, i) => {
        if (replies[i].ok) return replies[i].body;
        return replies[i].status === 404 ? { ...job, status: "failed", error: "The model was deleted." } : job;
      });
      if (jobs.some((job) => job.status === "training")) return setTraining({ ...training, jobs });
      if (jobs[0].status === "failed") {
        return setTraining({ name: training.name, status: "failed", error: jobs[0].error });
      }
      setTraining(null);
      ready(jobs.filter((job) => job.status === "ready"));
    }, POLL_MS);
    return () => clearTimeout(timer);
  }, [training]);

  return { training, start };
}
