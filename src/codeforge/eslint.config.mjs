import tseslint from '/opt/deps/node_modules/typescript-eslint/dist/index.js';
import security from '/opt/deps/node_modules/eslint-plugin-security/index.js';
import globals from '/opt/deps/node_modules/globals/index.js';

export default [
  {
    files: ['**/*.{js,mjs,jsx,ts,tsx}'],
    languageOptions: { parser: tseslint.parser, sourceType: 'module', globals: { ...globals.node, ...globals.browser, ...globals.vitest } },
    plugins: { security },
    rules: {
      'no-eval': 'error', 'no-implied-eval': 'error', 'no-new-func': 'error', 'no-undef': 'off',
      'no-dupe-keys': 'error', 'no-unreachable': 'error', 'no-constant-condition': 'error',
      'security/detect-child-process': 'error', 'security/detect-eval-with-expression': 'error',
      'security/detect-unsafe-regex': 'error', 'security/detect-pseudoRandomBytes': 'error',
    },
  },
];
