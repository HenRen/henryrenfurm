/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,

  // Don't expose "X-Powered-By: Next.js" to clients
  poweredByHeader: false,

  // Allow images from Supabase storage
  images: {
    remotePatterns: [
      {
        protocol: "https",
        hostname: "*.supabase.co",
        pathname: "/storage/v1/object/public/**",
      },
    ],
  },

  // Proxy /api/backend/* → FastAPI so the browser never needs to know
  // the backend origin and CORS is handled at the Next.js edge.
  async rewrites() {
    const backendUrl = process.env.NEXT_PUBLIC_BACKEND_URL;
    if (!backendUrl) return [];
    return [
      {
        source: "/api/backend/:path*",
        destination: `${backendUrl}/api/v1/:path*`,
      },
    ];
  },
};

export default nextConfig;
