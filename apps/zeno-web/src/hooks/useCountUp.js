import { useState, useEffect, useRef } from 'react';

/**
 * Custom hook for smooth count-up animation
 * @param {number} end - The target number to count to
 * @param {number} duration - Animation duration in milliseconds (default: 2000)
 * @param {boolean} shouldAnimate - Whether to start animation (default: true)
 * @param {number} decimals - Number of decimal places (default: 0)
 * @returns {string} - The current animated value as formatted string
 */
export function useCountUp(end, duration = 2000, shouldAnimate = true, decimals = 0) {
  // Ensure end is a valid number
  const safeEnd = typeof end === 'number' && !isNaN(end) && isFinite(end) ? end : 0;
  const [count, setCount] = useState(0);
  const startTimeRef = useRef(null);
  const animationFrameRef = useRef(null);
  const startValueRef = useRef(0);
  const previousEndRef = useRef(safeEnd);
  const isFirstMountRef = useRef(true);
  const countRef = useRef(0);

  // Keep countRef in sync with count
  useEffect(() => {
    countRef.current = count;
  }, [count]);

  useEffect(() => {
    // Clean up any existing animation
    if (animationFrameRef.current) {
      cancelAnimationFrame(animationFrameRef.current);
    }

    if (!shouldAnimate) {
      setCount(safeEnd);
      countRef.current = safeEnd;
      previousEndRef.current = safeEnd;
      isFirstMountRef.current = false;
      return;
    }

    // On first mount or when end value changes significantly, start from 0 or current
    if (isFirstMountRef.current) {
      startValueRef.current = 0;
      previousEndRef.current = safeEnd;
      isFirstMountRef.current = false;
    } else if (Math.abs(previousEndRef.current - safeEnd) > 0.01) {
      startValueRef.current = countRef.current;
      previousEndRef.current = safeEnd;
    }

    // If safeEnd is 0, just set it immediately
    if (safeEnd === 0) {
      setCount(0);
      return;
    }

    const startAnimation = () => {
      startTimeRef.current = performance.now();

      const animate = (currentTime) => {
        if (!startTimeRef.current) {
          startTimeRef.current = currentTime;
        }

        const elapsed = currentTime - startTimeRef.current;
        const progress = Math.min(elapsed / duration, 1);

        // Easing function (ease-out cubic)
        const easeOutCubic = 1 - Math.pow(1 - progress, 3);
        const current = startValueRef.current + (safeEnd - startValueRef.current) * easeOutCubic;

        setCount(current);
        countRef.current = current;

        if (progress < 1) {
          animationFrameRef.current = requestAnimationFrame(animate);
        } else {
          setCount(safeEnd);
          countRef.current = safeEnd;
        }
      };

      animationFrameRef.current = requestAnimationFrame(animate);
    };

    startAnimation();

    return () => {
      if (animationFrameRef.current) {
        cancelAnimationFrame(animationFrameRef.current);
      }
    };
  }, [safeEnd, duration, shouldAnimate]);

  // Format the number based on decimals
  const formatNumber = (num) => {
    if (decimals === 0) {
      return Math.round(num).toString();
    }
    return parseFloat(num.toFixed(decimals)).toString();
  };

  return formatNumber(count);
}

/**
 * Hook for currency count-up animation
 * @param {number} end - The target amount
 * @param {string} currency - Currency symbol (default: '$')
 * @param {number} duration - Animation duration (default: 2000)
 * @returns {string} - Formatted currency string
 */
export function useCountUpCurrency(end, currency = '$', duration = 2000) {
  const count = useCountUp(end, duration, true, 2);
  
  return `${currency}${parseFloat(count).toLocaleString('en-US', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2
  })}`;
}

