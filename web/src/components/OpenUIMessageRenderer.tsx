"use client";

import React from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Renderer } from "@openuidev/react-lang";
import {
  nakshatraOpenUILibrary,
  isOpenUIResponse,
  normalizeOpenUIResponse,
} from "@/lib/openui/nakshatraLibrary";

interface ErrorBoundaryProps {
  fallback: React.ReactNode;
  resetKey: string;
  children: React.ReactNode;
}

interface ErrorBoundaryState {
  hasError: boolean;
}

class OpenUIErrorBoundary extends React.Component<ErrorBoundaryProps, ErrorBoundaryState> {
  constructor(props: ErrorBoundaryProps) {
    super(props);
    this.state = { hasError: false };
  }

  static getDerivedStateFromError(): ErrorBoundaryState {
    return { hasError: true };
  }

  componentDidUpdate(prevProps: ErrorBoundaryProps) {
    if (prevProps.resetKey !== this.props.resetKey && this.state.hasError) {
      this.setState({ hasError: false });
    }
  }

  render() {
    if (this.state.hasError) {
      return this.props.fallback;
    }
    return this.props.children;
  }
}

interface Props {
  text: string;
  isStreaming?: boolean;
  onFollowUp?: (question: string) => void;
}

export const OpenUIMessageRenderer: React.FC<Props> = React.memo(function OpenUIMessageRenderer({
  text,
  isStreaming = false,
  onFollowUp,
}: Props) {
  const openui = isOpenUIResponse(text);
  const normalized = openui ? normalizeOpenUIResponse(text) : text;
  const markdownFallback = (
    <ReactMarkdown remarkPlugins={[remarkGfm]}>{normalized}</ReactMarkdown>
  );

  const handleClick = (e: React.MouseEvent<HTMLDivElement>) => {
    if (!onFollowUp) return;
    const btn = (e.target as HTMLElement).closest("[data-openui-followup]") as HTMLElement | null;
    const followUp = btn?.getAttribute("data-openui-followup");
    if (followUp) {
      onFollowUp(followUp);
    }
  };

  if (!openui) {
    return <div className="markdown-chat-body">{markdownFallback}</div>;
  }

  // Cards appear in one piece when the stream finishes. Rendering a partial
  // OpenUI program would flash raw code or half-built cards.
  if (isStreaming) {
    return (
      <div className="markdown-chat-body" aria-hidden="true">
        <div className="skeleton" style={{ height: "14px", width: "55%" }} />
        <div className="skeleton" style={{ height: "14px", width: "88%", marginTop: "8px" }} />
        <div className="skeleton" style={{ height: "14px", width: "42%", marginTop: "8px" }} />
      </div>
    );
  }

  return (
    <div className="markdown-chat-body" onClick={handleClick}>
      <OpenUIErrorBoundary fallback={markdownFallback} resetKey={`${isStreaming}:${text}`}>
        <Renderer
          library={nakshatraOpenUILibrary}
          response={normalized}
          isStreaming={isStreaming}
        />
      </OpenUIErrorBoundary>
    </div>
  );
});

OpenUIMessageRenderer.displayName = "OpenUIMessageRenderer";
