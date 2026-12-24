export default {
  output: 'export',
  images: { unoptimized: true },
  webpack: (config) => {
    // Sucrase and react-dom/server are only used inside the worker; neither needs Node built-ins there.
    config.resolve.fallback = { ...config.resolve.fallback, fs: false, path: false };
    return config;
  },
};
