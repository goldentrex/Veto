import { z } from "zod";

export const JEV_ENDPOINT = "https://api.typesafe.ai/v1/systemone";
export const JEV_MODEL = "jev-latest";
export const JEV_TIMEOUT_MS = 2_000;
export const MAX_MCP_BODY_BYTES = 64 * 1024;
export const MAX_STATE_BYTES = 32 * 1024;
export const MAX_UPSTREAM_BODY_BYTES = 64 * 1024;
export const MAX_QUESTIONS = 12;

const questionIdSchema = z
  .string()
  .regex(/^[A-Za-z][A-Za-z0-9_-]{0,63}$/);
const instructionSchema = z.string().min(1).max(1_200);
const choiceLabelSchema = z
  .string()
  .regex(/^[A-Za-z][A-Za-z0-9_-]{0,31}$/);
const choiceCriteriaSchema = z
  .record(choiceLabelSchema, z.string().min(1).max(400))
  .refine((value) => {
    const count = Object.keys(value).length;
    return count >= 2 && count <= 12;
  }, "choice criteria must contain 2 to 12 options");

const noulQuestionSchema = z
  .object({
    type: z.literal("noul"),
    instructions: instructionSchema,
  })
  .strict();
const choiceQuestionSchema = z
  .object({
    type: z.literal("choice"),
    instructions: instructionSchema,
    criteria: choiceCriteriaSchema,
  })
  .strict();
const scoreQuestionSchema = z
  .object({
    type: z.literal("score"),
    instructions: instructionSchema,
    criteria: z.array(z.string().min(1).max(400)).min(2).max(10),
  })
  .strict();

export const questionSchema = z.discriminatedUnion("type", [
  noulQuestionSchema,
  choiceQuestionSchema,
  scoreQuestionSchema,
]);

export const stateSchema = z
  .record(z.string().min(1).max(64), z.json())
  .superRefine((value, context) => {
    if (new TextEncoder().encode(JSON.stringify(value)).byteLength > MAX_STATE_BYTES) {
      context.addIssue({
        code: "custom",
        message: `state exceeds ${MAX_STATE_BYTES} bytes`,
      });
    }
  });

export const questionsSchema = z
  .record(questionIdSchema, questionSchema)
  .superRefine((value, context) => {
    const count = Object.keys(value).length;
    if (count < 1 || count > MAX_QUESTIONS) {
      context.addIssue({
        code: "custom",
        message: `questions must contain 1 to ${MAX_QUESTIONS} entries`,
      });
    }
  });

export const jevInputSchema = z
  .object({
    state: stateSchema,
    questions: questionsSchema,
  })
  .strict();

const confidenceSchema = z.number().finite().min(0).max(1);
const probabilitySchema = z.record(
  choiceLabelSchema,
  z.number().finite().min(0).max(1),
);
const noulAnswerSchema = z
  .object({
    type: z.literal("noul"),
    noul: z.number().finite().min(0).max(1),
    confidence: confidenceSchema,
  })
  .strip();
const choiceAnswerSchema = z
  .object({
    type: z.literal("choice"),
    choice: choiceLabelSchema,
    confidence: confidenceSchema,
    probabilities: probabilitySchema.optional(),
  })
  .strip();
const scoreAnswerSchema = z
  .object({
    type: z.literal("score"),
    score: z.number().finite(),
    confidence: confidenceSchema,
  })
  .strip();

export const answerSchema = z.discriminatedUnion("type", [
  noulAnswerSchema,
  choiceAnswerSchema,
  scoreAnswerSchema,
]);

const upstreamEnvelopeSchema = z.object({
  answers: z.record(questionIdSchema, answerSchema),
});

export const jevOutputSchema = z.object({
  model: z.literal(JEV_MODEL),
  answers: z.record(questionIdSchema, answerSchema),
});

export type JevInput = z.infer<typeof jevInputSchema>;
export type JevOutput = z.infer<typeof jevOutputSchema>;
export type Fetcher = (
  input: RequestInfo | URL,
  init?: RequestInit,
) => Promise<Response>;

export class JevProxyError extends Error {
  constructor(
    readonly code:
      | "upstream_timeout"
      | "upstream_auth_failed"
      | "upstream_rate_limited"
      | "upstream_rejected"
      | "upstream_unavailable"
      | "upstream_invalid_response",
  ) {
    super(code);
    this.name = "JevProxyError";
  }
}

async function readBoundedBody(
  body: ReadableStream<Uint8Array> | null,
  maxBytes: number,
): Promise<Uint8Array> {
  if (!body) {
    return new Uint8Array();
  }
  const reader = body.getReader();
  const chunks: Uint8Array[] = [];
  let total = 0;
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) {
        break;
      }
      total += value.byteLength;
      if (total > maxBytes) {
        await reader.cancel();
        throw new JevProxyError("upstream_invalid_response");
      }
      chunks.push(value);
    }
  } finally {
    reader.releaseLock();
  }
  const output = new Uint8Array(total);
  let offset = 0;
  for (const chunk of chunks) {
    output.set(chunk, offset);
    offset += chunk.byteLength;
  }
  return output;
}

function normalizeAnswers(input: JevInput, raw: unknown): JevOutput {
  const parsed = upstreamEnvelopeSchema.safeParse(raw);
  if (!parsed.success) {
    throw new JevProxyError("upstream_invalid_response");
  }
  for (const [questionId, answer] of Object.entries(parsed.data.answers)) {
    const question = input.questions[questionId];
    if (!question) {
      throw new JevProxyError("upstream_invalid_response");
    }
    if (answer.type === "noul" && question.type !== "noul") {
      throw new JevProxyError("upstream_invalid_response");
    }
    if (answer.type === "choice") {
      if (question.type !== "choice" || !(answer.choice in question.criteria)) {
        throw new JevProxyError("upstream_invalid_response");
      }
      if (
        answer.probabilities &&
        Object.keys(answer.probabilities).some(
          (label) => !(label in question.criteria),
        )
      ) {
        throw new JevProxyError("upstream_invalid_response");
      }
    }
    if (
      answer.type === "score" &&
      (question.type !== "score" ||
        answer.score < 0 ||
        answer.score > question.criteria.length - 1)
    ) {
      throw new JevProxyError("upstream_invalid_response");
    }
  }
  return { model: JEV_MODEL, answers: parsed.data.answers };
}

export async function callJev(
  apiKey: string,
  input: JevInput,
  fetcher: Fetcher = fetch,
): Promise<JevOutput> {
  let response: Response;
  try {
    response = await fetcher(JEV_ENDPOINT, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${apiKey}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        state: input.state,
        model: JEV_MODEL,
        questions: input.questions,
      }),
      redirect: "error",
      signal: AbortSignal.timeout(JEV_TIMEOUT_MS),
    });
  } catch (error) {
    if (
      error instanceof DOMException &&
      (error.name === "AbortError" || error.name === "TimeoutError")
    ) {
      throw new JevProxyError("upstream_timeout");
    }
    throw new JevProxyError("upstream_unavailable");
  }

  if (!response.ok) {
    if (response.status === 401 || response.status === 403) {
      throw new JevProxyError("upstream_auth_failed");
    }
    if (response.status === 429) {
      throw new JevProxyError("upstream_rate_limited");
    }
    if (response.status >= 400 && response.status < 500) {
      throw new JevProxyError("upstream_rejected");
    }
    throw new JevProxyError("upstream_unavailable");
  }

  const contentLength = Number(response.headers.get("content-length"));
  if (
    Number.isFinite(contentLength) &&
    contentLength > MAX_UPSTREAM_BODY_BYTES
  ) {
    throw new JevProxyError("upstream_invalid_response");
  }

  let raw: unknown;
  try {
    const bytes = await readBoundedBody(
      response.body,
      MAX_UPSTREAM_BODY_BYTES,
    );
    raw = JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(bytes));
  } catch (error) {
    if (error instanceof JevProxyError) {
      throw error;
    }
    throw new JevProxyError("upstream_invalid_response");
  }
  return normalizeAnswers(input, raw);
}
