import type { ReactNode } from "react";
import type { Failure as FailureData } from "../api";

export function Failure({ failure, children }: { failure: FailureData; children?: ReactNode }) {
  return (
    <div className="failure" role="alert">
      <p>{failure.message}</p>
      {children}
    </div>
  );
}
