import { writeFile } from "node:fs/promises";
import openapiTS, { astToString, COMMENT_HEADER } from "openapi-typescript";
import ts from "typescript";

const contract = new URL("../../../contracts/v1.openapi.json", import.meta.url);
const output = new URL("../src/shared/api.generated.ts", import.meta.url);
const ast = await openapiTS(contract, {
  transform(schema) {
    if (schema.type === "string" && schema.format === "binary") {
      return ts.factory.createTypeReferenceNode("Blob");
    }
  },
});
await writeFile(output, COMMENT_HEADER + astToString(ast));
