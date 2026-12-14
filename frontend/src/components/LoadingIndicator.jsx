import React, { useEffect, useState } from 'react';
import { GraduationCap } from 'lucide-react';

const STATUS_MESSAGES = [
  'Searching university policy documents...',
  'Reviewing relevant policy sections...',
  'Generating your answer...'
];

export default function LoadingIndicator() {
  const [stage, setStage] = useState(0);

  useEffect(() => {
    const reviewTimer = setTimeout(() => setStage(1), 12000);
    const answerTimer = setTimeout(() => setStage(2), 35000);
    return () => {
      clearTimeout(reviewTimer);
      clearTimeout(answerTimer);
    };
  }, []);

  return (
    <div className="working-state animate-fade-in" role="status" aria-live="polite">
      <div className="assistant-avatar assistant-avatar--working"><GraduationCap size={18} /></div>
      <div className="working-card">
        <div className="working-card-top">
          <div className="working-orbit"><span /><span /><span /></div>
          <div>
            <strong>Working on your answer</strong>
            <p>{STATUS_MESSAGES[stage]}</p>
          </div>
        </div>
        <div className="working-track" aria-hidden="true"><span /></div>
        <span className="working-note">A local model can take a little while to respond. Keep this page open.</span>
      </div>
    </div>
  );
}
