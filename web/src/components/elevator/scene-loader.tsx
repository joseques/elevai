"use client";

import dynamic from "next/dynamic";

const ElevatorScene = dynamic(() => import("./elevator-scene"), { ssr: false });

export function SceneLoader() {
  return (
    <div className="fixed inset-0 -z-0">
      <ElevatorScene />
    </div>
  );
}
