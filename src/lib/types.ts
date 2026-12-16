export type BuilderPlatform = "anything" | "lovable" | "bolt" | "generic";

export type FindingStatus = "auto-migrated" | "shimmed" | "manual-review";

export type FindingSeverity = "low" | "medium" | "high";

export interface FieldSpec {
  name: string;
  type: string;
  required?: boolean;
  default?: unknown;
  description?: string;
}

export interface ModelSpec {
  name: string;
  table?: string;
  description?: string;
  fields: FieldSpec[];
}

export interface EndpointSpec {
  method: string;
  path: string;
  summary?: string;
  request_model?: string;
  response_model?: string;
  auth_required?: boolean;
  binding?: string;
}

export interface PageSpec {
  route: string;
  title: string;
  description?: string;
  components?: string[];
  auth_required?: boolean;
}

export interface RawBuilderManifest {
  platform?: BuilderPlatform;
  name?: string;
  slug?: string;
  version?: string;
  description?: string;
  dependencies?: Record<string, string>;
  auth?: { provider?: string; session_mode?: string };
  env?: Record<string, { description?: string; required?: boolean; example?: string } | string>;
  models?: ModelSpec[];
  endpoints?: EndpointSpec[];
  pages?: PageSpec[];
}

export interface LockInFinding {
  category: string;
  severity: FindingSeverity;
  sourceSymbol: string;
  portableTarget: string;
  status: FindingStatus;
  message: string;
}

export interface MigrationPreview {
  projectName: string;
  sourcePlatform: BuilderPlatform;
  portabilityScore: number;
  findings: LockInFinding[];
  generatedSchemasPy: string;
  generatedTypesTs: string;
  generatedApiClientTs: string;
  generatedRoutesPy: string;
}
