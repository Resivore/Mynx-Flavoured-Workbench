import struct,gzip,io

def decode_nbt(raw):
 if raw[:2]==b'\x1f\x8b':raw=gzip.decompress(raw)
 f=io.BytesIO(raw)
 def unpack(fmt):return struct.unpack('>'+fmt,f.read(struct.calcsize('>'+fmt)))[0]
 def string():return f.read(unpack('H')).decode('utf-8',errors='replace')
 def value(t):
  if t in (1,2,3,4,5,6):return unpack({1:'b',2:'h',3:'i',4:'q',5:'f',6:'d'}[t])
  if t==7:return list(f.read(unpack('i')))
  if t==8:return string()
  if t==9:
   child=unpack('B');n=unpack('i');return [value(child) for _ in range(n)]
  if t==10:
   d={}
   while (child:=unpack('B'))!=0:
    name=string();d[name]=value(child)
   return d
  if t in (11,12):return [unpack('i' if t==11 else 'q') for _ in range(unpack('i'))]
  raise ValueError(t)
 t=unpack('B');name=string();return value(t)
