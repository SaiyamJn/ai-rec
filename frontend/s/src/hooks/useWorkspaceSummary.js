import { useCallback, useEffect, useState } from "react";
import { backend, webhooks } from "@/api";

/** The user's projects, registered apps and total requests. A service that is down leaves its list empty. */
export default function useWorkspaceSummary() {
  const [state, setState] = useState({ projects: [], apps: [], loading: true, error: "" });

  const reload = useCallback(async () => {
    const [projects, apps] = await Promise.allSettled([backend("/projects/"), webhooks("/apps")]);
    const failed = [
      projects.status === "rejected" && `Could not load projects. ${projects.reason.message}`,
      apps.status === "rejected" && `Could not load apps. ${apps.reason.message}`,
    ];
    setState({
      projects: projects.value || [],
      apps: apps.value || [],
      loading: false,
      error: failed.filter(Boolean).join(" "),
    });
  }, []);

  useEffect(() => {
    reload();
    window.addEventListener("focus", reload); // a customer's website can set its own webhook address meanwhile
    return () => window.removeEventListener("focus", reload);
  }, [reload]);

  return { ...state, totalRequests: state.apps.reduce((sum, app) => sum + app.request_count, 0), reload };
}
