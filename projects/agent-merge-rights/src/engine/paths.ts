export const isCode = (path: string): boolean => /\.[cm]?[jt]sx?$/.test(path) && !path.endsWith(".d.ts") && !/(^|\/)(node_modules|dist)\//.test(path) && !/(^|\/)[^/]*\.config\.[^/]+$/.test(path);
export const isTestSupport = (path: string): boolean => /(\.|\/)(test|spec)s?[./]|(^|\/)(__tests__|__mocks__|__fixtures__|fixtures|test-utils|test-helpers)(\/|\.)/.test(path);
export const isTest = (path: string) => /\.(test|spec)\.[cm]?[jt]sx?$/.test(path);
