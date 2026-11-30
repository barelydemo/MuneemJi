"use client";

import { useEffect, useState } from "react";

export default function Home() {
  const [health, setHealth] = useState("checking...");

  useEffect(() => {
    fetch(`${process.env.NEXT_PUBLIC_API_URL}/health`)
      .then((res) => res.json())
      .then((data) => setHealth(JSON.stringify(data)))
      .catch((err) => setHealth(`error: ${String(err)}`));
  }, []);

  return (
    <main style={{ padding: 32 }}>
      <h1>MuneemJi</h1>
      <p>API health: {health}</p>
    </main>
  );
}
