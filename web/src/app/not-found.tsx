import Link from "next/link";

export default function NotFound() {
  return (
    <div className="space-y-2">
      <h1 className="text-2xl font-semibold">Page not found</h1>
      <Link href="/" className="text-blue-700 underline dark:text-blue-400">
        Check an answer
      </Link>
    </div>
  );
}
