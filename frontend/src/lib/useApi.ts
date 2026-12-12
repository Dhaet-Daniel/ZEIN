import { useCallback, useEffect, useState } from "react";
import { api } from "./api";
import { useAuth } from "../context/AuthContext";

type ApiState<T> = { data: T | null; loading: boolean; error: string | null };

export function useApi<T = any>(path: string | null) {
  const { token } = useAuth();
  const [state, setState] = useState<ApiState<T>>({ data: null, loading: Boolean(path), error: null });
  const [nonce, setNonce] = useState(0);

  useEffect(() => {
    if (!path || !token) {
      setState((s) => ({ ...s, loading: false }));
      return;
    }
    let active = true;
    setState({ data: null, loading: true, error: null });
    api<T>(path, { token })
      .then((result) => {
        if (active) setState({ data: result, loading: false, error: null });
      })
      .catch((err) => {
        if (active) setState({ data: null, loading: false, error: err?.message || "Request failed" });
      });
    return () => {
      active = false;
    };
  }, [path, token, nonce]);

  const reload = useCallback(() => setNonce((value) => value + 1), []);
  return { data: state.data, loading: state.loading, error: state.error, reload };
}
