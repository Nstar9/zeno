import { userInitial } from '../hooks/useCurrentUser';

export default function UserAvatar({ user, size = 32, radius = 9, fontSize = 12 }) {
  const initial = userInitial(user);
  const url = user?.avatar_url;

  if (url) {
    return (
      <img
        src={url}
        alt=""
        referrerPolicy="no-referrer"
        style={{
          width: size,
          height: size,
          borderRadius: radius,
          objectFit: 'cover',
          flexShrink: 0,
          display: 'block',
        }}
      />
    );
  }

  return (
    <span
      style={{
        width: size,
        height: size,
        borderRadius: radius,
        background: 'linear-gradient(145deg,#16B8A6,#0E8C80)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        fontWeight: 700,
        fontSize,
        color: '#fff',
        flexShrink: 0,
      }}
    >
      {initial}
    </span>
  );
}
