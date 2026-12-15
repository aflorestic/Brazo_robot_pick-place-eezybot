function [s, sd, sdd] = eezy_perfil(t, T, tipo)
%EEZY_PERFIL  Perfil de tiempo normalizado s(t) entre 0 y 1 para un tramo de duracion T.
%   tipo = 'cubica'      s = 3 tau^2 - 2 tau^3                     (vel. nula en extremos)
%          'quintica'    s = 10 tau^3 - 15 tau^4 + 6 tau^5         (vel. y acel. nulas en extremos)
%          'trapezoidal' aceleracion constante el 25 % del tiempo, crucero y frenado simetrico
tau = min(max(t / T, 0), 1);
switch lower(tipo)
    case 'cubica'
        s   = 3*tau.^2 - 2*tau.^3;
        sd  = (6*tau - 6*tau.^2) / T;
        sdd = (6 - 12*tau) / T^2;
    case 'quintica'
        s   = 10*tau.^3 - 15*tau.^4 + 6*tau.^5;
        sd  = (30*tau.^2 - 60*tau.^3 + 30*tau.^4) / T;
        sdd = (60*tau - 180*tau.^2 + 120*tau.^3) / T^2;
    case 'trapezoidal'
        ta = 0.25 * T;
        vmax = 1 / (T - ta);
        a = vmax / ta;
        tt = min(max(t, 0), T);
        s = zeros(size(tt)); sd = s; sdd = s;
        k1 = tt < ta;  k2 = tt >= ta & tt < T - ta;  k3 = tt >= T - ta;
        s(k1) = 0.5*a*tt(k1).^2;               sd(k1) = a*tt(k1);         sdd(k1) = a;
        s(k2) = 0.5*a*ta^2 + vmax*(tt(k2)-ta); sd(k2) = vmax;             sdd(k2) = 0;
        s(k3) = 1 - 0.5*a*(T - tt(k3)).^2;     sd(k3) = a*(T - tt(k3));   sdd(k3) = -a;
    otherwise
        error('perfil desconocido: %s', tipo);
end
end
