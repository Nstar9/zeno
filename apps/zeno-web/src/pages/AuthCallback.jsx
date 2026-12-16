import { useEffect } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { setSession } from '../utils/auth';
import { syncUserFromServer, refreshAccessToken } from '../utils/session';
import { resolvePostAuthRedirect } from '../utils/checkoutPlan';

export default function AuthCallback() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();

  useEffect(() => {
    const accessToken = searchParams.get('access_token');
    const refreshToken = searchParams.get('refresh_token');
    const error = searchParams.get('error');

    if (error) {
      console.error('OAuth error:', error);
      navigate(`/signup?error=${error}`);
      return;
    }

    if (!accessToken || !refreshToken) {
      navigate('/signup?error=oauth_failed');
      return;
    }

    let active = true;

    (async () => {
      setSession({ accessToken, refreshToken });
      let user = await syncUserFromServer();
      if (!user) {
        await refreshAccessToken();
        user = await syncUserFromServer();
      }
      if (active) await resolvePostAuthRedirect(navigate);
    })();

    return () => { active = false; };
  }, [navigate, searchParams]);

  return (
    <div className="min-h-screen bg-white flex items-center justify-center">
      <div className="text-center">
        <div className="w-16 h-16 border-4 border-teal-500 border-t-transparent rounded-full animate-spin mx-auto mb-4"></div>
        <p className="text-gray-600">Completing sign-in…</p>
      </div>
    </div>
  );
}
