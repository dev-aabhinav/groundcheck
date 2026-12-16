import { CheckForm } from "@/components/CheckForm";

export default function CheckPage() {
  return (
    <div className="space-y-6">
      <div className="max-w-3xl space-y-2">
        <h1 className="text-2xl font-semibold">Is this AI answer backed by its sources?</h1>
        <p className="text-zinc-700 dark:text-zinc-300">
          Paste an answer and the sources it cites. GroundCheck splits the answer into claims,
          checks each claim against each source, says whether the citations point at the right
          source, and describes what kind of site each source is.
        </p>
      </div>
      <CheckForm />
    </div>
  );
}
