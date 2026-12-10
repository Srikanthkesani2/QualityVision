import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { api } from "./api";

// Backend is the user's local Flask server, reachable only from the browser: fetch client-side.
type Q = Record<string, string | number | undefined>;
export const useProducts = () => useQuery({queryKey:["products"],queryFn:api.products});
export const useHealth = () => useQuery({ queryKey: ["health"], queryFn: api.health, refetchInterval: 15000, retry: 0 });
export const useDashboard = () => useQuery({ queryKey: ["dashboard"], queryFn: api.dashboard });
export const useSuppliers = (q?: Q) => useQuery({ queryKey: ["suppliers", q ?? {}], queryFn: () => api.suppliers(q) });
export const useBatches = (q?: Q) => useQuery({ queryKey: ["batches", q ?? {}], queryFn: () => api.batches(q) });
export const useInspections = (q?: Q) => useQuery({ queryKey: ["inspections", q ?? {}], queryFn: () => api.inspections(q) });
export const useInspection = (id: number | null) =>
  useQuery({ queryKey: ["inspection", id], queryFn: () => api.inspection(id!), enabled: id !== null });
export const useReport = (id: number | null) =>
  useQuery({ queryKey: ["report", id], queryFn: () => api.report(id!), enabled: id !== null });
export const useModel = (product = "bottle") =>
  useQuery({
    queryKey: ["model", product],
    queryFn: () => api.model(product),
  });
export const useSamples = (product: string | null = "bottle") =>
  useQuery({
    queryKey: ["samples", product],
    queryFn: () => api.samples(product!),
    enabled: product !== null,
  });

export function useMut<A, R>(fn: (a: A) => Promise<R>, invalidate: string[], success?: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: () => {
      invalidate.forEach((k) => qc.invalidateQueries({ queryKey: [k] }));
      if (success) toast.success(success);
    },
    onError: (e: Error) => toast.error(e.message),
  });
}
