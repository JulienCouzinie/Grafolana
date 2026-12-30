import next from "eslint-config-next";
import nextTypeScript from "eslint-config-next/typescript";

const eslintConfig = [
  ...next,
  ...nextTypeScript,
  { ignores: [".next/**", "out/**", "build/**", "next-env.d.ts"] },
];

export default eslintConfig;