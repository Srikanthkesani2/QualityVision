import { Activity, Boxes, Brain, FileText, Gauge, History, ScanSearch, Settings, Truck, Users } from "lucide-react";

export const NAV = [
  { to: "/", label: "Overview", icon: Gauge },
  { to: "/suppliers", label: "Suppliers", icon: Users },
  { to: "/products", label: "Products", icon: Boxes },
  { to: "/batches", label: "Batches", icon: Boxes },
  { to: "/delivery", label: "Delivery tracking", icon: Truck },
  { to: "/inspect", label: "AI inspection", icon: ScanSearch },
  { to: "/history", label: "Inspection history", icon: History },
  { to: "/reports", label: "Reports", icon: FileText },
  { to: "/model", label: "AI model", icon: Brain },
  { to: "/settings", label: "Settings", icon: Settings },
] as const;
export const ActivityIcon = Activity;
