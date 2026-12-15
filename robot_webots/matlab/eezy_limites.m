function [ok, motivo] = eezy_limites(q, P)
%EEZY_LIMITES  Comprueba los limites articulares de q = [q1 q2 q3] (radianes).
if nargin < 2, P = eezy_parametros(); end
e = 1e-9;
b = q(2) + q(3);
dentro = @(v, L) v >= L(1) - e && v <= L(2) + e;
ok = dentro(q(1), P.lim.q1) && dentro(q(2), P.lim.q2) && dentro(q(3), P.lim.q3) && dentro(b, P.lim.beta);
if ok
    motivo = 'alcanzable';
else
    motivo = sprintf('fuera de los limites articulares: q1=%.1f, q2=%.1f, q3=%.1f (beta=%.1f) grados', ...
        rad2deg(q(1)), rad2deg(q(2)), rad2deg(q(3)), rad2deg(b));
end
end
