import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Fail the build on type errors (the default), and keep the app self-contained:
  // it only talks to the GroundCheck API at NEXT_PUBLIC_API_URL.
  reactStrictMode: true,
  poweredByHeader: false,
};

export default nextConfig;
