import Button from '@/components/ui/Button';
import { useGoogleAuth } from '@/lib/oauth';

type Props = {
  submitting: boolean;
  onError: (message: string) => void;
  onSuccess: () => Promise<void>;
};

/** Isolated so Google hooks only run when this component is mounted (configured platforms). */
export default function GoogleSignInButton({ submitting, onError, onSuccess }: Props) {
  const { signInWithGoogle, googleReady } = useGoogleAuth();

  return (
    <Button
      title="Continue with Google"
      variant="secondary"
      disabled={!googleReady || submitting}
      onPress={async () => {
        try {
          await signInWithGoogle();
          await onSuccess();
        } catch (err) {
          const e = err as { response?: { data?: { message?: string } }; message?: string };
          onError(e.response?.data?.message || e.message || 'Google Sign-In failed.');
        }
      }}
    />
  );
}
