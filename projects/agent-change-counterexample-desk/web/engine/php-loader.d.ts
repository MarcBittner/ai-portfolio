declare module "php-loader" {
  export const init: (runtime: string, options: Record<string, unknown>) => unknown;
  export const dependencyFilename: string;
  export const dependenciesTotalSize: number;
}
