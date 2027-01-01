import pyarrow.dataset as ds, pyarrow.fs as fs, pyarrow.compute as pc, pyarrow.parquet as pq,os,time
s3=fs.S3FileSystem(anonymous=True,region='us-west-2',proxy_options=os.environ.get('HTTPS_PROXY') or os.environ['https_proxy'])
t=time.time()
b=(pc.field('bbox','xmin')>118)&(pc.field('bbox','xmax')<122.3)&(pc.field('bbox','ymin')>21.8)&(pc.field('bbox','ymax')<26.5)
D=ds.dataset('overturemaps-us-west-2/release/2026-12-16.0/theme=transportation/type=segment/',filesystem=s3,format='parquet');print(D.schema.names)
T=D.to_table(columns=['id','geometry','connectors','class','subclass','names','routes','road_flags','level_rules','access_restrictions','destinations'],filter=b&(pc.field('class').isin(['motorway','trunk','primary'])|(pc.field('subclass')=='link')))
pq.write_table(T,'seg.parquet');print(T.num_rows,time.time()-t)
