import { z } from "zod";

export const pitchSubmissionSchema = z.object({
  startupName: z
    .string()
    .trim()
    .min(2, "Startup name must be at least 2 characters.")
    .max(100, "Startup name must be under 100 characters."),
  industry: z
    .string()
    .trim()
    .min(2, "Specify your primary industry or vertical.")
    .max(80, "Industry must be under 80 characters."),
  problemStatement: z
    .string()
    .trim()
    .min(20, "Describe the problem in at least 20 characters.")
    .max(1500, "Keep the problem statement under 1,500 characters."),
  proposedSolution: z
    .string()
    .trim()
    .min(20, "Describe your proposed solution in at least 20 characters.")
    .max(1500, "Keep the proposed solution under 1,500 characters."),
  targetAudience: z
    .string()
    .trim()
    .min(10, "Define your target customer or ICP in at least 10 characters.")
    .max(600, "Keep the target audience under 600 characters."),
  businessModel: z
    .string()
    .trim()
    .min(10, "Outline your business model in at least 10 characters.")
    .max(800, "Keep the business model under 800 characters."),
  revenueModel: z
    .string()
    .trim()
    .min(10, "Explain how you price and monetize in at least 10 characters.")
    .max(800, "Keep the revenue model under 800 characters."),
  fundingRequirement: z
    .string()
    .trim()
    .min(2, "Specify your target raise and intended runway.")
    .max(200, "Keep funding requirement under 200 characters."),
  additionalDescription: z
    .string()
    .trim()
    .max(2000, "Keep additional context under 2,000 characters.")
    .optional()
    .or(z.literal("")),
});

export type PitchSubmissionFormValues = z.infer<typeof pitchSubmissionSchema>;
