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

export const OpenUIMessageRenderer: React.FC<Props> = ({
  text,
  isStreaming = false,
  onFollowUp,
}) => {
  const markdownFallback = (
    <ReactMarkdown remarkPlugins={[remarkGfm]}>{text}</ReactMarkdown>
  );

  const handleClick = (e: React.MouseEvent<HTMLDivElement>) => {
    if (!onFollowUp) return;
    const btn = (e.target as HTMLElement).closest("[data-openui-followup]") as HTMLElement | null;
    const followUp = btn?.getAttribute("data-openui-followup");
    if (followUp) {
      onFollowUp(followUp);
    }
  };

  if (!isOpenUIResponse(text)) {
    return <div className="markdown-chat-body">{markdownFallback}</div>;
  }

  return (
    <div className="markdown-chat-body" onClick={handleClick}>
      <OpenUIErrorBoundary fallback={markdownFallback} resetKey={`${isStreaming}:${text}`}>
        <Renderer
          library={nakshatraOpenUILibrary}
          response={normalizeOpenUIResponse(text)}
          isStreaming={isStreaming}
        />
      </OpenUIErrorBoundary>
    </div>
  );
};
