import type { Metadata } from "next";
import { SavedCheckView } from "@/components/SavedCheckView";

export const metadata: Metadata = { title: "Saved check", robots: { index: false } };

type Props = { params: Promise<{ id: string }> };

// The page shell is static; the report is fetched in the browser from the API,
// so a share link works wherever the API is reachable.
export default async function SavedCheckPage({ params }: Props) {
  const { id } = await params;
  return <SavedCheckView id={id} />;
}
