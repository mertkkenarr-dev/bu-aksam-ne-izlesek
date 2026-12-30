import hooks from 'eslint-plugin-react-hooks';
import tseslint from 'typescript-eslint';

export default tseslint.config(...tseslint.configs.strict, {
  files: ['src/**/*.{ts,tsx}'],
  plugins: { 'react-hooks': hooks },
  rules: {
    ...hooks.configs.recommended.rules,
    // noUncheckedIndexedAccess makes every matrix read optional; the lengths are checked where the files are opened.
    '@typescript-eslint/no-non-null-assertion': 'off',
  },
});
