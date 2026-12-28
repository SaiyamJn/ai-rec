const nextConfig = {
  // Without these, "next dev" writes an AGENTS.md here
  agentRules: false,
  experimental: { agentUpgrade: false },
  devIndicators: { position: "bottom-right" }, // not on the rail
  turbopack: { root: import.meta.dirname },
};

export default nextConfig;
